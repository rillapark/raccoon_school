"""The single entry point for LLM calls.

Every agent calls models through `LLMClient.complete_json`. It handles:
- model settings from agents.yaml (never hardcoded),
- network retries (LiteLLM `num_retries`),
- JSON extraction + Pydantic validation, with one corrective re-request,
- cost accounting per run and the `run_budget_usd` cap.
"""

from __future__ import annotations

import json
import logging
import re
import threading
from dataclasses import dataclass
from typing import Any, Callable, Generic, TypeVar

import litellm
from pydantic import BaseModel, ValidationError

from app.config import AppConfig, ModelSettings

logger = logging.getLogger(__name__)

litellm.suppress_debug_info = True  # errors are reported through our own events

T = TypeVar("T", bound=BaseModel)
CompletionFn = Callable[..., Any]

JSON_FENCE = re.compile(r"```(?:json)?\s*(.*?)```", re.DOTALL)


class LLMError(Exception):
    """Base class for errors raised by the LLM wrapper."""


class LLMParseError(LLMError):
    """The model did not return schema-valid JSON, even after one retry."""


class BudgetExceeded(LLMError):
    """The run's cost reached run_budget_usd."""


class CostTracker:
    """Thread-safe per-run cost accumulator (parallel branches share it)."""

    def __init__(self, budget_usd: float) -> None:
        self.budget_usd = budget_usd
        self._spent: dict[str, float] = {}
        self._lock = threading.Lock()

    def spent(self, run_id: str) -> float:
        with self._lock:
            return self._spent.get(run_id, 0.0)

    def ensure_within_budget(self, run_id: str) -> None:
        spent = self.spent(run_id)
        if spent >= self.budget_usd:
            raise BudgetExceeded(
                f"비용 한도 초과: ${spent:.4f} / ${self.budget_usd:.2f}"
            )

    def add(self, run_id: str, cost: float) -> float:
        with self._lock:
            total = self._spent.get(run_id, 0.0) + cost
            self._spent[run_id] = total
            return total


@dataclass
class LLMResult(Generic[T]):
    output: T
    model: str
    tokens: int
    cost_usd: float
    attempts: int


def extract_json(text: str) -> Any:
    """Parse JSON from a model reply, tolerating code fences and chatter."""
    text = text.strip()
    fenced = JSON_FENCE.search(text)
    if fenced:
        text = fenced.group(1).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        start, end = text.find("{"), text.rfind("}")
        if start == -1 or end <= start:
            raise
        return json.loads(text[start : end + 1])


def parse_output(text: str, schema: type[T]) -> T:
    return schema.model_validate(extract_json(text))


def _retry_message(error: Exception) -> str:
    return (
        "직전 응답을 JSON 스키마로 검증하지 못했습니다.\n"
        f"오류: {str(error)[:1500]}\n"
        "설명 없이 스키마에 맞는 JSON 객체 하나만 다시 출력하세요."
    )


class LLMClient:
    def __init__(
        self,
        config: AppConfig,
        completion_fn: CompletionFn | None = None,
        tracker: CostTracker | None = None,
    ) -> None:
        self.config = config
        self.completion_fn = completion_fn or litellm.completion
        self.tracker = tracker or CostTracker(config.limits.run_budget_usd)

    def complete_json(
        self,
        *,
        run_id: str,
        agent_id: str,
        system: str,
        user: str,
        schema: type[T],
    ) -> LLMResult[T]:
        """Call the agent's model and return validated output.

        Raises BudgetExceeded before a call if the run is over budget,
        and LLMParseError if the reply is invalid twice.
        """
        settings = self.config.model_for(agent_id)
        messages: list[dict[str, str]] = [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ]
        tokens, cost = 0, 0.0
        last_error: Exception | None = None

        for attempt in (1, 2):
            self.tracker.ensure_within_budget(run_id)
            response = self._call(settings, messages, agent_id)
            call_tokens, call_cost = _usage(response)
            tokens += call_tokens
            cost += call_cost
            self.tracker.add(run_id, call_cost)

            text = response.choices[0].message.content or ""
            try:
                output = parse_output(text, schema)
                return LLMResult(output, settings.model, tokens, cost, attempt)
            except (json.JSONDecodeError, ValidationError) as e:
                last_error = e
                logger.warning("%s 응답 파싱 실패 (시도 %d): %s", agent_id, attempt, e)
                messages += [
                    {"role": "assistant", "content": text},
                    {"role": "user", "content": _retry_message(e)},
                ]

        raise LLMParseError(
            f"{agent_id} 응답이 스키마와 맞지 않습니다: {last_error}"
        )

    def _call(self, settings: ModelSettings, messages: list[dict[str, str]], agent_id: str) -> Any:
        kwargs: dict[str, Any] = {
            "model": settings.model,
            "messages": messages,
            "temperature": settings.temperature,
            "max_tokens": settings.max_tokens,
            "num_retries": settings.num_retries,
            # e.g. some reasoning models reject a custom temperature
            "drop_params": True,
            "metadata": {"agent_id": agent_id},  # for logging and the mock model
        }
        if _supports_json_mode(settings.model):
            kwargs["response_format"] = {"type": "json_object"}
        return self.completion_fn(**kwargs)


def _supports_json_mode(model: str) -> bool:
    try:
        params = litellm.get_supported_openai_params(model=model) or []
    except Exception:  # unknown provider/model
        return False
    return "response_format" in params


def _usage(response: Any) -> tuple[int, float]:
    usage = getattr(response, "usage", None)
    tokens = int(getattr(usage, "total_tokens", 0) or 0)
    hidden_cost = (getattr(response, "_hidden_params", None) or {}).get("response_cost")
    if hidden_cost is not None:  # LiteLLM already priced this response
        return tokens, float(hidden_cost)
    try:
        cost = float(litellm.completion_cost(completion_response=response) or 0.0)
    except Exception as e:  # model missing from LiteLLM's price map
        logger.warning("비용 계산 실패, 0으로 처리합니다: %s", e)
        cost = 0.0
    return tokens, cost
