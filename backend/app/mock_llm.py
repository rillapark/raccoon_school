"""Scripted stand-in model for running without API keys (RACCOON_MOCK_LLM=1 / --mock).

The graph, events and storage run for real; only the model replies are canned:
- job_analyst writes a weak first draft (empty gap evidence) and a proper
  rewrite once it receives reviewer feedback,
- reviewer rejects drafts with empty evidence and passes the rest.
So one run shows reject → rewrite → pass. Cost is recorded as 0.
A posting containing `[mock:always-reject]` keeps failing review, which
exercises the human-review step.
"""

from __future__ import annotations

import json
import re
import time
from typing import Any

import litellm

from app.config import AppConfig, DevOverride
from app.llm import CompletionFn

MOCK_MODEL = "mock/scripted"
_CARRIER_MODEL = "openai/mock-scripted"  # LiteLLM needs a known provider for mock_response
ALWAYS_REJECT = "[mock:always-reject]"
TITLE = re.compile(r"^\s*\[(?P<company>[^\]]+)\]\s*(?P<position>.+)$")
ASCII_TERM = re.compile(r"[A-Za-z][A-Za-z0-9+#.]+")


def use_mock_model(config: AppConfig) -> AppConfig:
    """Copy of the config where every agent shows the mock model name."""
    agents = config.agents_config.model_copy(
        update={"dev_override": DevOverride(enabled=True, model=MOCK_MODEL)}
    )
    return config.model_copy(update={"agents_config": agents})


def _section(text: str, heading: str) -> str:
    match = re.search(rf"^## {heading}\n(.*?)(?=^## |\Z)", text, re.DOTALL | re.MULTILINE)
    return match.group(1).strip() if match else ""


def analyst_reply(user: str) -> dict[str, Any]:
    posting = _section(user, "채용공고")
    stubborn = ALWAYS_REJECT in posting
    posting = posting.replace(ALWAYS_REJECT, "")
    lines = [l.strip() for l in posting.splitlines() if l.strip()]
    title = TITLE.match(lines[0]) if lines else None
    bullets = [l.lstrip("-• ").strip() for l in lines if l.startswith(("-", "•"))] or lines[1:4]
    terms = list(dict.fromkeys(ASCII_TERM.findall(posting)))[:6]
    rewrite = "## 검수관 피드백" in user and not stubborn
    gaps = [
        {"skill": b[:24], "evidence": f'"{b}"' if rewrite else "", "priority": "high" if i == 0 else "medium"}
        for i, b in enumerate(bullets[-2:])
    ]
    return {
        "company": title.group("company") if title else "미기재",
        "position": title.group("position").strip() if title else "미기재",
        "must_have": bullets[:3] if rewrite else bullets[:2] + ["박사 학위"],
        "nice_to_have": bullets[3:5],
        "keywords": terms,
        "gaps": gaps,
    }


def reviewer_reply(user: str) -> dict[str, Any]:
    try:
        draft = json.loads(_section(user, "결과물"))
    except json.JSONDecodeError:
        draft = {}
    empty = [i for i, g in enumerate(draft.get("gaps", [])) if not g.get("evidence")]
    if empty:
        return {
            "verdict": "reject",
            "score": 45,
            "issues": [
                {"type": "no_source", "location": f"gaps[{i}].evidence", "comment": "공고 근거 인용이 없음"}
                for i in empty
            ],
            "fix_instructions": "각 갭의 evidence에 해당 공고 문장을 따옴표로 그대로 인용하세요.",
        }
    return {"verdict": "pass", "score": 90, "issues": [], "fix_instructions": ""}


def mock_completion(delay_s: float = 1.5) -> CompletionFn:
    """A completion function with the litellm.completion call shape."""

    def complete(**kwargs: Any) -> Any:
        agent = (kwargs.get("metadata") or {}).get("agent_id")
        user = kwargs["messages"][1]["content"]
        if agent == "job_analyst":
            reply = analyst_reply(user)
        elif agent == "reviewer":
            reply = reviewer_reply(user)
        else:
            raise ValueError(f"mock model has no script for agent '{agent}'")
        time.sleep(delay_s)  # stands in for model latency so the classroom is watchable
        response = litellm.completion(
            model=_CARRIER_MODEL, messages=kwargs["messages"],
            mock_response=json.dumps(reply, ensure_ascii=False),
        )
        response.model = MOCK_MODEL
        response._hidden_params["response_cost"] = 0.0
        return response

    return complete
