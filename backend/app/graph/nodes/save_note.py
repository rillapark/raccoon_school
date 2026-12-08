"""Saves an approved result as markdown under notes/<run_id>/ (릴라씨 사물함)."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from app.graph.nodes.common import Deps
from app.graph.state import PostingState
from app.schemas import JobAnalysis

PRIORITY_KO = {"high": "높음", "medium": "중간", "low": "낮음"}


def approval_label(state: PostingState) -> tuple[str, str]:
    """(approved_by, Korean label)."""
    status = state.get("status")
    if status == "human_approved":
        return "human", "사람 승인 (검수 한도 초과 후)"
    if status == "human_edited":
        return "human", "사람 수정 후 승인 (검수 한도 초과 후)"
    review = state.get("review") or {}
    return "reviewer", f"검수관 통과 ({review.get('score', '?')}점)"


def slug(text: str, limit: int = 30) -> str:
    cleaned = re.sub(r"[^\w가-힣]+", "_", text).strip("_")
    return cleaned[:limit] or "untitled"


def _cell(text: str) -> str:
    return " ".join(text.split()).replace("|", "\\|")


def _bullets(items: list[str]) -> str:
    return "\n".join(f"- {i}" for i in items) if items else "- (없음)"


def render_markdown(state: PostingState, deps: Deps, analysis: JobAnalysis) -> str:
    _, label = approval_label(state)
    review = state.get("review") or {}
    cfg = deps.config
    lines = [
        f"# {analysis.company} — {analysis.position}",
        "",
        f"- 실행 ID: `{state['run_id']}` / 공고 {state['posting_index'] + 1}",
        f"- 승인: {label}",
        f"- 재작성 횟수: {state.get('retry_count', 0)}",
        f"- 작성: {cfg.display_name('job_analyst')} (`{cfg.model_for('job_analyst').model}`)"
        f" / 검수: {cfg.display_name('reviewer')} (`{cfg.model_for('reviewer').model}`)",
        "",
        "## 필수 역량",
        _bullets(analysis.must_have),
        "",
        "## 우대 사항",
        _bullets(analysis.nice_to_have),
        "",
        "## 키워드",
        " · ".join(f"`{k}`" for k in analysis.keywords) or "(없음)",
        "",
        "## 갭 분석",
        "| 우선순위 | 부족한 역량 | 공고 근거 |",
        "|---|---|---|",
        *[
            f"| {PRIORITY_KO[g.priority]} | {_cell(g.skill)} | {_cell(g.evidence)} |"
            for g in sorted(analysis.gaps, key=lambda g: list(PRIORITY_KO).index(g.priority))
        ],
    ]
    if not analysis.gaps:
        lines.append("| - | (갭 없음) | - |")
    if review:
        lines += ["", "## 마지막 검수 의견", f"- 판정: {review['verdict']} / {review['score']}점"]
        lines += [f"- [{i['type']}] {i['location']}: {i['comment']}" for i in review["issues"]]
        if review.get("fix_instructions"):
            lines += ["", f"> {_cell(review['fix_instructions'])}"]
    lines += ["", "## 공고 원문", "", "```text", state["posting"].strip(), "```", ""]
    return "\n".join(lines)


def run(state: PostingState, deps: Deps) -> dict[str, Any]:
    author = state["current_author"]
    analysis = JobAnalysis.model_validate(state["drafts"][author])
    run_dir: Path = deps.notes_dir / state["run_id"]
    run_dir.mkdir(parents=True, exist_ok=True)
    path = run_dir / (
        f"{state['posting_index'] + 1:02d}_{slug(analysis.company)}_{slug(analysis.position)}.md"
    )
    path.write_text(render_markdown(state, deps, analysis), encoding="utf-8")

    approved_by, _ = approval_label(state)
    deps.store.save_artifact(
        run_id=state["run_id"], agent=author, content=analysis.model_dump(),
        review=state.get("review"), approved_by=approved_by, note_path=str(path),
    )
    deps.bus.emit(state["run_id"], author, "done", f"사물함에 저장: {analysis.company}")
    return {
        "status": "saved",
        "approved": [
            {
                "posting_index": state["posting_index"],
                "agent": author,
                "approved_by": approved_by,
                "note_path": str(path),
                "content": analysis.model_dump(),
            }
        ],
    }
