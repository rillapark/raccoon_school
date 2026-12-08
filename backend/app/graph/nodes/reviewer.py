"""검수관: scores another agent's draft and passes or rejects it."""

from __future__ import annotations

from typing import Any

from app.graph.nodes.common import Deps, abort, system_prompt, to_json
from app.graph.state import PostingState
from app.llm import BudgetExceeded, LLMParseError
from app.schemas import Review

AGENT = "reviewer"

ARTIFACT_KIND = {"job_analyst": "채용공고 분석 (JobAnalysis)"}


def build_user_message(state: PostingState) -> str:
    author = state["current_author"]
    return "\n\n".join(
        [
            f"## 검수 대상\n작성자: {author}\n종류: {ARTIFACT_KIND.get(author, author)}",
            f"## 원문 자료\n{state['posting']}",
            f"## 프로필\n{to_json(state['profile'])}",
            f"## 결과물\n{to_json(state['drafts'][author])}",
        ]
    )


def bubble(review: Review) -> str:
    if review.verdict == "pass":
        return f"통과! {review.score}점"
    first = review.issues[0].comment if review.issues else review.fix_instructions
    return f"반려 {review.score}점: {first}"


def run(state: PostingState, deps: Deps) -> dict[str, Any]:
    run_id = state["run_id"]
    author = state["current_author"]
    deps.bus.emit(run_id, AGENT, "thinking", "원문과 대조하며 채점 중")
    try:
        result = deps.llm.complete_json(
            run_id=run_id,
            agent_id=AGENT,
            system=system_prompt(AGENT, Review),
            user=build_user_message(state),
            schema=Review,
        )
    except BudgetExceeded as e:
        return abort(state, deps, AGENT, "비용 한도 초과로 중단", str(e))
    except LLMParseError as e:
        return abort(state, deps, AGENT, "응답 형식 오류로 중단", str(e))
    except Exception as e:
        return abort(state, deps, AGENT, "모델 호출 실패", f"{type(e).__name__}: {e}")

    review = result.output
    action = "review_pass" if review.verdict == "pass" else "review_reject"
    deps.bus.emit(
        run_id, AGENT, action, bubble(review),
        target=author, tokens=result.tokens, cost_usd=result.cost_usd,
    )
    return {"review": review.model_dump(), "cost_usd": result.cost_usd}
