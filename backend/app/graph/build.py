"""Phase 1 graph assembly (docs/SPEC.md §7).

Per posting (subgraph, run in parallel via Send):

    START → job_analyst → reviewer ─┬─ pass ─────────────────→ save_note → END
                 ↑                  ├─ reject & retry < N ───→ job_analyst
                 │                  └─ reject & retry ≥ N ───→ await_human → human_review
                                                                 ├─ approve/edit → save_note
                                                                 └─ abort ───────→ END
    Any node that aborts (budget, parse error) → END.

Run graph: START ─(Send per posting)→ posting ─→ finish → END
"""

from __future__ import annotations

from typing import Any

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph
from langgraph.types import Send

from app.graph.nodes import human_review, job_analyst, reviewer, save_note
from app.graph.nodes.common import Deps
from app.graph.state import AcademyState, PostingOutput, PostingState


def route_after_author(state: PostingState) -> str:
    return END if state.get("status") == "aborted" else "reviewer"


def make_route_after_review(max_retries: int):
    def route_after_review(state: PostingState) -> str:
        if state.get("status") == "aborted":
            return END
        if state["review"]["verdict"] == "pass":
            return "save_note"
        if state.get("retry_count", 0) < max_retries:
            return "job_analyst"
        return "await_human"

    return route_after_review


def route_after_human(state: PostingState) -> str:
    return "save_note" if state.get("status") in ("human_approved", "human_edited") else END


def build_posting_graph(deps: Deps) -> CompiledStateGraph:
    g = StateGraph(PostingState, output_schema=PostingOutput)
    g.add_node("job_analyst", lambda s: job_analyst.run(s, deps))
    g.add_node("reviewer", lambda s: reviewer.run(s, deps))
    g.add_node("await_human", lambda s: human_review.await_human(s, deps))
    g.add_node("human_review", lambda s: human_review.human_review(s, deps))
    g.add_node("save_note", lambda s: save_note.run(s, deps))

    g.add_edge(START, "job_analyst")
    g.add_conditional_edges("job_analyst", route_after_author, ["reviewer", END])
    g.add_conditional_edges(
        "reviewer",
        make_route_after_review(deps.config.limits.max_review_retries),
        ["save_note", "job_analyst", "await_human", END],
    )
    g.add_edge("await_human", "human_review")
    g.add_conditional_edges("human_review", route_after_human, ["save_note", END])
    g.add_edge("save_note", END)
    return g.compile()


def fan_out(state: AcademyState) -> list[Send] | str:
    if not state["postings"]:
        return "finish"
    shared = {k: state[k] for k in ("run_id", "request", "profile")}
    return [
        Send("posting", {**shared, "posting": text, "posting_index": i, "retry_count": 0, "drafts": {}})
        for i, text in enumerate(state["postings"])
    ]


def finish(state: AcademyState, deps: Deps) -> dict[str, Any]:
    saved = len(state.get("approved", []))
    total = len(state["postings"])
    deps.bus.emit(state["run_id"], "system", "done", f"실행 종료: 노트 {saved}/{total}개 저장")
    return {}


def build_graph(deps: Deps, checkpointer: BaseCheckpointSaver | None = None) -> CompiledStateGraph:
    g = StateGraph(AcademyState)
    g.add_node("posting", build_posting_graph(deps))
    g.add_node("finish", lambda s: finish(s, deps))
    g.add_conditional_edges(START, fan_out, ["posting", "finish"])
    g.add_edge("posting", "finish")
    g.add_edge("finish", END)
    return g.compile(checkpointer=checkpointer)
