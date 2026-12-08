"""Phase 1 graph: branching, retry limit, human review, errors, budget, events."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command

from app.events import Event, EventBus
from app.graph.build import build_graph
from app.graph.nodes.common import Deps
from app.llm import CostTracker, LLMClient
from app.store import Store
from tests.conftest import MockCompletion
from tests.fixtures import BAD_ANALYSIS, GOOD_ANALYSIS, PASS_REVIEW, POSTING, REJECT_REVIEW, j

ANALYST = "openai/gpt-5.5"
REVIEWER = "anthropic/claude-sonnet-5-5"


class Harness:
    def __init__(self, config, tmp_path: Path, replies: dict[str, list[str]], budget: float | None = None,
                 bad_first_draft: dict[str, Any] | None = None) -> None:
        self.mock = MockCompletion(replies)
        self.store = Store()
        self.events: list[Event] = []
        tracker = CostTracker(budget if budget is not None else config.limits.run_budget_usd)
        self.deps = Deps(
            config=config,
            llm=LLMClient(config, completion_fn=self.mock, tracker=tracker),
            bus=EventBus(self.store, [self.events.append]),
            store=self.store,
            notes_dir=tmp_path / "notes",
            bad_first_draft=bad_first_draft,
        )
        self.graph = build_graph(self.deps, checkpointer=InMemorySaver())
        self.thread = {"configurable": {"thread_id": "run-1"}}

    def start(self, postings: list[str] | None = None) -> dict[str, Any]:
        state = {"run_id": "run-1", "request": "분석해줘", "profile": {"skills": ["Python", "SQL"]},
                 "postings": postings or [POSTING]}
        return self.graph.invoke(state, self.thread)

    def resume(self, result: dict[str, Any], decision: dict[str, Any]) -> dict[str, Any]:
        resume = {i.id: decision for i in result["__interrupt__"]}
        return self.graph.invoke(Command(resume=resume), self.thread)

    def trace(self) -> list[tuple[str, str]]:
        return [(e.agent, e.action) for e in self.events]

    def notes(self) -> list[Path]:
        return sorted((self.deps.notes_dir / "run-1").glob("*.md")) if (self.deps.notes_dir / "run-1").exists() else []


def test_pass_saves_note_with_expected_event_order(config, tmp_path):
    h = Harness(config, tmp_path, {ANALYST: [j(GOOD_ANALYSIS)], REVIEWER: [j(PASS_REVIEW)]})
    result = h.start()

    assert h.trace() == [
        ("job_analyst", "thinking"),
        ("job_analyst", "writing"),
        ("job_analyst", "handoff"),
        ("reviewer", "thinking"),
        ("reviewer", "review_pass"),
        ("job_analyst", "done"),
        ("system", "done"),
    ]
    handoff, verdict = h.events[2], h.events[4]
    assert handoff.target == "reviewer" and verdict.target == "job_analyst"
    assert h.events[1].tokens and h.events[1].cost_usd  # writing carries usage

    assert len(result["approved"]) == 1 and result["approved"][0]["approved_by"] == "reviewer"
    assert result["cost_usd"] == pytest.approx(h.deps.llm.tracker.spent("run-1"))
    [note] = h.notes()
    text = note.read_text(encoding="utf-8")
    assert "# 가상반도체 — 공정 데이터 분석가" in text
    assert "검수관 통과 (88점)" in text and "| 높음 | SPC |" in text
    assert len(h.store.list_artifacts("run-1")) == 1
    assert len(h.store.list_events("run-1")) == len(h.events)


def test_reject_triggers_rewrite_with_fix_instructions(config, tmp_path):
    h = Harness(config, tmp_path, {
        ANALYST: [j(BAD_ANALYSIS), j(GOOD_ANALYSIS)],
        REVIEWER: [j(REJECT_REVIEW), j(PASS_REVIEW)],
    })
    result = h.start()

    actions = [a for _, a in h.trace()]
    assert actions.count("review_reject") == 1 and actions.count("review_pass") == 1
    rewrite_prompt = h.mock.calls_for(ANALYST)[1]["messages"][-1]["content"]
    assert REJECT_REVIEW["fix_instructions"] in rewrite_prompt
    assert "## 이전 초안" in rewrite_prompt and "양자컴퓨팅" in rewrite_prompt
    assert result["approved"][0]["content"]["gaps"][0]["skill"] == "SPC"
    assert "재작성 횟수: 1" in h.notes()[0].read_text(encoding="utf-8")


def rejecting_harness(config, tmp_path) -> Harness:
    # max_review_retries = 2 → 1 draft + 2 rewrites, all rejected → human
    return Harness(config, tmp_path, {
        ANALYST: [j(BAD_ANALYSIS)] * 3,
        REVIEWER: [j(REJECT_REVIEW)] * 3,
    })


def test_reject_over_limit_goes_to_human(config, tmp_path):
    h = rejecting_harness(config, tmp_path)
    result = h.start()

    assert "__interrupt__" in result
    payload = result["__interrupt__"][0].value
    assert payload["retry_count"] == 2 and payload["review"]["verdict"] == "reject"
    assert len(h.mock.calls_for(ANALYST)) == 3 and len(h.mock.calls_for(REVIEWER)) == 3
    assert h.trace()[-1] == ("job_analyst", "waiting_human")
    assert h.notes() == []

    result = h.resume(result, {"action": "approve"})
    assert result["approved"][0]["approved_by"] == "human"
    assert "사람 승인" in h.notes()[0].read_text(encoding="utf-8")
    assert [a for _, a in h.trace()].count("waiting_human") == 1  # not re-emitted on resume
    assert len(h.mock.calls) == 6  # no extra model calls after resume


def test_human_can_replace_draft(config, tmp_path):
    h = rejecting_harness(config, tmp_path)
    result = h.resume(h.start(), {"action": "edit", "draft": GOOD_ANALYSIS})
    assert result["approved"][0]["content"]["gaps"][0]["skill"] == "SPC"
    assert "사람 수정 후 승인" in h.notes()[0].read_text(encoding="utf-8")


def test_human_can_discard(config, tmp_path):
    h = rejecting_harness(config, tmp_path)
    result = h.resume(h.start(), {"action": "abort"})
    assert result.get("approved", []) == [] and h.notes() == []
    assert result["failures"][0]["reason"] == "사람 검토에서 폐기"
    assert h.trace()[-1] == ("system", "done")


def test_invalid_json_twice_emits_error_and_stops(config, tmp_path):
    h = Harness(config, tmp_path, {ANALYST: ["JSON 아님", '{"company": "x"}'], REVIEWER: []})
    result = h.start()

    assert len(h.mock.calls_for(ANALYST)) == 2  # one re-request
    assert h.mock.calls_for(REVIEWER) == []
    assert ("job_analyst", "error") in h.trace()
    assert result["failures"][0]["agent"] == "job_analyst"
    assert h.notes() == []


def test_budget_exceeded_stops_run(config, tmp_path):
    h = Harness(config, tmp_path, {ANALYST: [j(GOOD_ANALYSIS)], REVIEWER: [j(PASS_REVIEW)]}, budget=1e-9)
    result = h.start()

    assert h.mock.calls_for(REVIEWER) == []  # blocked before the call
    error = next(e for e in h.events if e.action == "error")
    assert error.agent == "reviewer" and "비용 한도" in error.summary
    assert "비용 한도 초과" in result["failures"][0]["reason"]
    assert h.notes() == []


def test_postings_run_in_parallel_branches(config, tmp_path):
    h = Harness(config, tmp_path, {ANALYST: [j(GOOD_ANALYSIS)] * 2, REVIEWER: [j(PASS_REVIEW)] * 2})
    result = h.start([POSTING, POSTING.replace("가상반도체", "가상칩스")])

    assert sorted(a["posting_index"] for a in result["approved"]) == [0, 1]
    assert [p.name[:2] for p in h.notes()] == ["01", "02"]
    assert h.events[-1].summary == "실행 종료: 노트 2/2개 저장"


def test_bad_first_draft_hook_skips_first_model_call(config, tmp_path):
    h = Harness(config, tmp_path, {
        ANALYST: [j(GOOD_ANALYSIS)],
        REVIEWER: [j(REJECT_REVIEW), j(PASS_REVIEW)],
    }, bad_first_draft=BAD_ANALYSIS)
    result = h.start()

    assert len(h.mock.calls_for(ANALYST)) == 1  # only the rewrite hit the model
    assert h.events[1].summary == "[테스트] 불량 초안 주입"
    assert result["approved"][0]["content"]["company"] == "가상반도체"
