"""Human review after too many rejections (LangGraph interrupt).

Split in two nodes because a node re-runs from the top when resumed:
`await_human` emits the event once, `human_review` holds the interrupt.

Resume value: {"action": "approve"} | {"action": "edit", "draft": {...}} | {"action": "abort"}
"""

from __future__ import annotations

from typing import Any

from langgraph.types import interrupt
from pydantic import ValidationError

from app.graph.nodes.common import Deps, abort
from app.graph.state import PostingState
from app.schemas import JobAnalysis

SCHEMAS = {"job_analyst": JobAnalysis}


def await_human(state: PostingState, deps: Deps) -> dict[str, Any]:
    rejections = state.get("retry_count", 0) + 1
    deps.bus.emit(
        state["run_id"], state["current_author"], "waiting_human",
        f"반려 {rejections}회, 사람 확인 기다려요",
    )
    return {}


def human_review(state: PostingState, deps: Deps) -> dict[str, Any]:
    author = state["current_author"]
    decision = interrupt(
        {
            "posting_index": state["posting_index"],
            "author": author,
            "draft": state["drafts"][author],
            "review": state.get("review"),
            "retry_count": state.get("retry_count", 0),
        }
    )
    action = (decision or {}).get("action")
    run_id = state["run_id"]

    if action == "approve":
        return {"status": "human_approved"}
    if action == "edit":
        try:
            draft = SCHEMAS[author].model_validate(decision.get("draft"))
        except ValidationError as e:
            return abort(state, deps, author, "사람 수정본 형식 오류", str(e))
        return {"status": "human_edited", "drafts": {**state["drafts"], author: draft.model_dump()}}

    deps.bus.emit(run_id, "system", "review_reject", "사람 검토: 이번 결과는 폐기", target=author)
    return {
        "status": "rejected_by_human",
        "failures": [
            {"posting_index": state["posting_index"], "agent": author, "reason": "사람 검토에서 폐기"}
        ],
    }
