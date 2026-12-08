import json

import pytest
from pydantic import BaseModel

from app.llm import BudgetExceeded, CostTracker, LLMClient, LLMParseError, extract_json
from tests.conftest import MockCompletion


class Answer(BaseModel):
    value: int


def make_client(config, replies, budget=None):
    mock = MockCompletion(replies)
    tracker = CostTracker(budget if budget is not None else config.limits.run_budget_usd)
    return LLMClient(config, completion_fn=mock, tracker=tracker), mock


def call(client, run_id="r1"):
    return client.complete_json(
        run_id=run_id, agent_id="job_analyst", system="sys", user="usr", schema=Answer
    )


def test_valid_json_is_parsed(config):
    client, mock = make_client(config, ['{"value": 7}'])
    result = call(client)
    assert result.output == Answer(value=7)
    assert result.attempts == 1
    assert result.model == "openai/gpt-5.5"
    assert result.tokens > 0 and result.cost_usd > 0
    sent = mock.calls[0]
    assert sent["model"] == "openai/gpt-5.5"  # from yaml, not hardcoded in nodes
    assert sent["temperature"] == 0.3 and sent["max_tokens"] == 4000
    assert sent["response_format"] == {"type": "json_object"}


def test_invalid_json_retries_once_then_succeeds(config):
    client, mock = make_client(config, ["죄송해요, 여기 있어요: 값은 7", '{"value": 7}'])
    result = call(client)
    assert result.output.value == 7
    assert result.attempts == 2
    retry_messages = mock.calls[1]["messages"]
    assert retry_messages[-2]["role"] == "assistant"
    assert "JSON" in retry_messages[-1]["content"]


def test_schema_mismatch_twice_raises(config):
    client, mock = make_client(config, ['{"value": "abc"}', '{"wrong": 1}'])
    with pytest.raises(LLMParseError):
        call(client)
    assert len(mock.calls) == 2  # exactly one re-request


def test_cost_accumulates_per_run(config):
    client, _ = make_client(config, ['{"value": 1}', '{"value": 2}', '{"value": 3}'])
    a = call(client, "run-a")
    b = call(client, "run-a")
    c = call(client, "run-b")
    assert client.tracker.spent("run-a") == pytest.approx(a.cost_usd + b.cost_usd)
    assert client.tracker.spent("run-b") == pytest.approx(c.cost_usd)


def test_budget_exceeded_blocks_next_call(config):
    client, mock = make_client(config, ['{"value": 1}', '{"value": 2}'], budget=1e-9)
    call(client)  # first call goes through and pushes spend over the cap
    with pytest.raises(BudgetExceeded):
        call(client)
    assert len(mock.calls) == 1  # the blocked call never reached the model


@pytest.mark.parametrize(
    "text",
    ['{"value": 1}', '```json\n{"value": 1}\n```', '결과입니다.\n{"value": 1}\n끝.'],
)
def test_extract_json_variants(text):
    assert extract_json(text) == {"value": 1}


def test_extract_json_failure():
    with pytest.raises(json.JSONDecodeError):
        extract_json("JSON 없음")
