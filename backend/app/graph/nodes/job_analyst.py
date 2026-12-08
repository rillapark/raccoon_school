"""공고분석관: extracts requirements from a posting and finds profile gaps."""

from __future__ import annotations

from typing import Any

from app.graph.nodes.common import Deps, abort, system_prompt, to_json
from app.graph.state import PostingState
from app.llm import BudgetExceeded, LLMParseError
from app.schemas import JobAnalysis

AGENT = "job_analyst"


def build_user_message(state: PostingState) -> str:
    parts = [
        f"## 요청\n{state['request']}",
        f"## 프로필\n{to_json(state['profile'])}",
        f"## 채용공고\n{state['posting']}",
    ]
    review = state.get("review")
    if review and review["verdict"] == "reject":
        parts += [
            f"## 이전 초안\n{to_json(state['drafts'][AGENT])}",
            "## 검수관 피드백\n"
            f"- 점수: {review['score']}\n"
            f"- 문제: {to_json(review['issues'])}\n"
            f"- 수정 지시: {review['fix_instructions']}",
        ]
    return "\n\n".join(parts)


def run(state: PostingState, deps: Deps) -> dict[str, Any]:
    run_id = state["run_id"]
    review = state.get("review")
    is_rewrite = bool(review and review["verdict"] == "reject")
    retry_count = state.get("retry_count", 0) + (1 if is_rewrite else 0)
    n = state["posting_index"] + 1

    thinking = f"반려 메모 반영해 공고 {n} 다시 쓰는 중" if is_rewrite else f"공고 {n} 읽는 중"
    deps.bus.emit(run_id, AGENT, "thinking", thinking)

    tokens: int | None = None
    cost = 0.0
    if deps.bad_first_draft is not None and not is_rewrite:
        analysis = JobAnalysis.model_validate(deps.bad_first_draft)
        note = "[테스트] 불량 초안 주입"
    else:
        try:
            result = deps.llm.complete_json(
                run_id=run_id,
                agent_id=AGENT,
                system=system_prompt(AGENT, JobAnalysis),
                user=build_user_message(state),
                schema=JobAnalysis,
            )
        except BudgetExceeded as e:
            return abort(state, deps, AGENT, "비용 한도 초과로 중단", str(e))
        except LLMParseError as e:
            return abort(state, deps, AGENT, "응답 형식 오류로 중단", str(e))
        except Exception as e:  # provider/auth/network errors from LiteLLM
            return abort(state, deps, AGENT, "모델 호출 실패", f"{type(e).__name__}: {e}")
        analysis, tokens, cost = result.output, result.tokens, result.cost_usd
        note = f"{analysis.company} 갭 {len(analysis.gaps)}개 찾음"

    deps.bus.emit(run_id, AGENT, "writing", note, tokens=tokens, cost_usd=cost)
    deps.bus.emit(run_id, AGENT, "handoff", "검수 부탁드려요", target="reviewer")
    return {
        "current_author": AGENT,
        "drafts": {**state.get("drafts", {}), AGENT: analysis.model_dump()},
        "review": None,
        "retry_count": retry_count,
        "status": "drafting",
        "cost_usd": cost,
    }
