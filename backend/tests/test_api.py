"""FastAPI routes and WebSocket stream (mocked models)."""

from __future__ import annotations

import threading
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.mock_llm import MOCK_MODEL, mock_completion
from tests.conftest import MockCompletion
from tests.fixtures import BAD_ANALYSIS, GOOD_ANALYSIS, PASS_REVIEW, POSTING, REJECT_REVIEW, j

ANALYST = "openai/gpt-5.5"
REVIEWER = "anthropic/claude-sonnet-5-5"


def make_client(repo, tmp_path, completion_fn) -> TestClient:
    app = create_app(repo_root=repo, completion_fn=completion_fn,
                     data_dir=tmp_path / "data", notes_dir=tmp_path / "notes")
    return TestClient(app)


def start(client: TestClient, postings: list[str] | None = None) -> str:
    res = client.post("/runs", json={"request": "분석해줘", "postings": postings or [POSTING]})
    assert res.status_code == 200
    return res.json()["run_id"]


def finish(client: TestClient, run_id: str) -> dict[str, Any]:
    client.app.state.runner.join(run_id, timeout=10)
    return client.get(f"/runs/{run_id}").json()


def test_agents_lists_name_tags(repo, tmp_path):
    with make_client(repo, tmp_path, MockCompletion([])) as client:
        body = client.get("/agents").json()
    assert body["mock"] is False
    assert {"id": "reviewer", "name": "검수관", "model": REVIEWER} in body["agents"]


def test_run_completes_and_events_are_replayable(repo, tmp_path):
    mock = MockCompletion({ANALYST: [j(GOOD_ANALYSIS)], REVIEWER: [j(PASS_REVIEW)]})
    with make_client(repo, tmp_path, mock) as client:
        run_id = start(client)
        run = finish(client, run_id)
        events = client.get(f"/runs/{run_id}/events").json()
        listed = client.get("/runs").json()

    assert run["status"] == "done" and run["cost_usd"] > 0
    assert run["approved"][0]["approved_by"] == "reviewer" and run["pending"] == []
    assert [e["action"] for e in events] == [
        "thinking", "writing", "handoff", "thinking", "review_pass", "done", "done",
    ]
    assert events[2]["target"] == "reviewer"
    assert listed[0]["id"] == run_id


def test_websocket_streams_live_events_then_status(repo, tmp_path):
    gate = threading.Event()
    inner = MockCompletion({ANALYST: [j(GOOD_ANALYSIS)], REVIEWER: [j(PASS_REVIEW)]})

    def gated(**kwargs: Any) -> Any:
        gate.wait(5)  # hold the run until the socket is connected
        return inner(**kwargs)

    with make_client(repo, tmp_path, gated) as client:
        run_id = start(client)
        with client.websocket_connect(f"/ws/runs/{run_id}") as ws:
            gate.set()
            messages = []
            while True:
                msg = ws.receive_json()
                messages.append(msg)
                if msg["type"] == "run" and msg["run"]["status"] == "done":
                    break

    events = [m["event"] for m in messages if m["type"] == "event"]
    assert [e["action"] for e in events][-3:] == ["review_pass", "done", "done"]
    assert len({e["id"] for e in events}) == len(events) == 7  # catch-up + live, no duplicates


def test_websocket_late_join_gets_history(repo, tmp_path):
    mock = MockCompletion({ANALYST: [j(GOOD_ANALYSIS)], REVIEWER: [j(PASS_REVIEW)]})
    with make_client(repo, tmp_path, mock) as client:
        run_id = start(client)
        finish(client, run_id)
        with client.websocket_connect(f"/ws/runs/{run_id}") as ws:
            messages = [ws.receive_json() for _ in range(8)]
    assert [m["type"] for m in messages] == ["event"] * 7 + ["run"]
    assert messages[-1]["run"]["status"] == "done"


def test_human_review_through_api(repo, tmp_path):
    mock = MockCompletion({ANALYST: [j(BAD_ANALYSIS)] * 3, REVIEWER: [j(REJECT_REVIEW)] * 3})
    with make_client(repo, tmp_path, mock) as client:
        run_id = start(client)
        run = finish(client, run_id)
        assert run["status"] == "waiting_human"
        [pending] = run["pending"]
        assert pending["draft"]["company"] == "가상반도체" and pending["review"]["verdict"] == "reject"

        url = f"/runs/{run_id}/approve"
        assert client.post(url, json={"interrupt_id": "nope", "action": "approve"}).status_code == 409
        bad_edit = {"interrupt_id": pending["interrupt_id"], "action": "edit", "draft": {"company": 1}}
        assert client.post(url, json=bad_edit).status_code == 422

        edit = {"interrupt_id": pending["interrupt_id"], "action": "edit", "draft": GOOD_ANALYSIS}
        assert client.post(url, json=edit).status_code == 202
        run = finish(client, run_id)

    assert run["status"] == "done" and run["pending"] == []
    assert run["approved"][0]["approved_by"] == "human"


def test_input_validation_and_404(repo, tmp_path):
    with make_client(repo, tmp_path, MockCompletion([])) as client:
        assert client.post("/runs", json={"postings": []}).status_code == 422
        assert client.post("/runs", json={"postings": ["  "]}).status_code == 422
        assert client.get("/runs/none").status_code == 404
        assert client.get("/runs/none/events").status_code == 404


def test_mock_mode_shows_reject_then_pass(repo, tmp_path, monkeypatch):
    monkeypatch.setenv("RACCOON_MOCK_LLM", "1")
    monkeypatch.setenv("RACCOON_MOCK_DELAY", "0")
    app = create_app(repo_root=repo, data_dir=tmp_path / "data", notes_dir=tmp_path / "notes")
    with TestClient(app) as client:
        assert client.get("/agents").json()["agents"][0]["model"] == MOCK_MODEL
        run_id = start(client)
        run = finish(client, run_id)
        actions = [e["action"] for e in client.get(f"/runs/{run_id}/events").json()]
    assert run["status"] == "done" and run["cost_usd"] == 0
    assert actions.count("review_reject") == 1 and actions.count("review_pass") == 1


@pytest.mark.parametrize("rewrite", [False, True])
def test_mock_analyst_reply_is_schema_valid(rewrite):
    from app.schemas import JobAnalysis
    from app.mock_llm import analyst_reply

    user = f"## 채용공고\n{POSTING}\n- SPC 경험\n- 공정 이해"
    if rewrite:
        user += "\n\n## 검수관 피드백\n수정"
    analysis = JobAnalysis.model_validate(analyst_reply(user))
    assert analysis.company == "가상반도체"
    assert all(g.evidence for g in analysis.gaps) is rewrite


def test_mock_always_reject_marker_reaches_human_review(repo, tmp_path, monkeypatch):
    monkeypatch.setenv("RACCOON_MOCK_LLM", "1")
    monkeypatch.setenv("RACCOON_MOCK_DELAY", "0")
    app = create_app(repo_root=repo, data_dir=tmp_path / "data", notes_dir=tmp_path / "notes")
    with TestClient(app) as client:
        run = finish(client, start(client, [POSTING + "\n[mock:always-reject]"]))
    assert run["status"] == "waiting_human" and len(run["pending"]) == 1


def test_mock_completion_requires_known_agent():
    fn = mock_completion(delay_s=0)
    with pytest.raises(ValueError):
        fn(model="x", messages=[{}, {"content": ""}], metadata={"agent_id": "planner"})
