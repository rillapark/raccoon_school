"""Phase 1 CLI.

    uv run python -m app.cli --postings postings.txt [--request "..."] [--bad-first-draft bad.json]

Separate multiple postings in the file with a line containing only `---`.
"""

from __future__ import annotations

import argparse
import json
import logging
import re
import secrets
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.types import Command
from pydantic import ValidationError

from app.config import REPO_ROOT, AppConfig, load_config
from app.events import EventBus, console_printer
from app.graph.build import build_graph
from app.graph.nodes.common import Deps
from app.llm import CompletionFn, LLMClient
from app.privacy import mask, mask_profile, profile_names
from app.schemas import JobAnalysis
from app.store import Store

DEFAULT_REQUEST = "이 채용공고를 분석하고 내 프로필과 비교해서 부족한 점을 알려줘."
SEPARATOR = re.compile(r"^\s*---\s*$", re.MULTILINE)

InputFn = Callable[[str], str]


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    p = argparse.ArgumentParser(prog="app.cli", description="너구리 이직사관학교 — 공고 분석 (Phase 1)")
    p.add_argument("--postings", type=Path, required=True, help="공고 텍스트 파일 (여러 개는 --- 줄로 구분)")
    p.add_argument("--request", default=DEFAULT_REQUEST, help="릴라씨 요청 문장")
    p.add_argument("--bad-first-draft", type=Path, help="[테스트] 첫 초안을 이 JSON으로 바꿔 반려 루프 확인")
    p.add_argument("--data-dir", type=Path, help="SQLite 저장 위치 (기본: <repo>/data)")
    p.add_argument("--notes-dir", type=Path, help="노트 저장 위치 (기본: <repo>/notes)")
    return p.parse_args(argv)


def read_postings(path: Path) -> list[str]:
    text = path.read_text(encoding="utf-8")
    return [chunk.strip() for chunk in SEPARATOR.split(text) if chunk.strip()]


def new_run_id() -> str:
    return f"{datetime.now():%Y%m%d-%H%M%S}-{secrets.token_hex(2)}"


def load_draft_file(path: Path) -> dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    return JobAnalysis.model_validate(data).model_dump()


def ask_human(payload: dict[str, Any], input_fn: InputFn) -> dict[str, Any]:
    """Show the stuck draft and its last review, then ask for a decision."""
    draft, review = payload["draft"], payload.get("review") or {}
    print("\n" + "=" * 60)
    print(f"🙋 공고 {payload['posting_index'] + 1}: 검수 한도를 넘어 사람 확인이 필요합니다.")
    print(f"   {draft.get('company')} — {draft.get('position')} / 재작성 {payload['retry_count']}회")
    if review:
        print(f"   마지막 검수: {review['verdict']} {review['score']}점")
        for issue in review.get("issues", []):
            print(f"   - [{issue['type']}] {issue['location']}: {issue['comment']}")
        print(f"   수정 지시: {review.get('fix_instructions', '')}")
    print("=" * 60)
    while True:
        choice = input_fn("[1] 그대로 승인  [2] 수정본 JSON 파일로 교체  [3] 폐기 > ").strip()
        if choice == "1":
            return {"action": "approve"}
        if choice == "3":
            return {"action": "abort"}
        if choice == "2":
            path = Path(input_fn("수정본 JSON 파일 경로 > ").strip()).expanduser()
            try:
                return {"action": "edit", "draft": load_draft_file(path)}
            except (OSError, json.JSONDecodeError, ValidationError) as e:
                print(f"   파일을 쓸 수 없습니다: {e}")


def make_deps(
    config: AppConfig,
    store: Store,
    notes_dir: Path,
    completion_fn: CompletionFn | None,
    bad_first_draft: dict[str, Any] | None,
) -> Deps:
    names = {a: config.display_name(a) for a in config.agents_config.agents}
    names["system"] = "시스템"
    bus = EventBus(store, [console_printer(names)])
    return Deps(
        config=config,
        llm=LLMClient(config, completion_fn=completion_fn),
        bus=bus,
        store=store,
        notes_dir=notes_dir,
        bad_first_draft=bad_first_draft,
    )


def run_status(result: dict[str, Any], total: int) -> str:
    saved = len(result.get("approved", []))
    if saved == total:
        return "done"
    return "partial" if saved else "failed"


def main(
    argv: list[str] | None = None,
    *,
    completion_fn: CompletionFn | None = None,
    input_fn: InputFn = input,
    repo_root: Path = REPO_ROOT,
) -> int:
    args = parse_args(argv)
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(name)s: %(message)s")

    config = load_config(repo_root)
    postings = read_postings(args.postings)
    if not postings:
        print("공고 파일이 비어 있습니다.", file=sys.stderr)
        return 2
    bad_draft = load_draft_file(args.bad_first_draft) if args.bad_first_draft else None

    data_dir = args.data_dir or repo_root / "data"
    notes_dir = args.notes_dir or repo_root / "notes"
    data_dir.mkdir(parents=True, exist_ok=True)
    store = Store(data_dir / "academy.db")
    deps = make_deps(config, store, notes_dir, completion_fn, bad_draft)

    run_id = new_run_id()
    names = profile_names(config.profile)
    store.create_run(run_id, args.request)
    print(f"🦝 실행 {run_id} 시작 — 공고 {len(postings)}개, 비용 한도 ${config.limits.run_budget_usd:.2f}")

    state = {
        "run_id": run_id,
        "request": mask(args.request, names),
        "profile": mask_profile(config.profile),
        "postings": postings,
    }
    thread = {"configurable": {"thread_id": run_id}}
    with SqliteSaver.from_conn_string(str(data_dir / "checkpoints.db")) as checkpointer:
        graph = build_graph(deps, checkpointer=checkpointer)
        result = graph.invoke(state, thread)
        while interrupts := result.get("__interrupt__"):
            resume = {i.id: ask_human(i.value, input_fn) for i in interrupts}
            result = graph.invoke(Command(resume=resume), thread)

    cost = deps.llm.tracker.spent(run_id)
    status = run_status(result, len(postings))
    store.update_run(run_id, status=status, cost_usd=cost)
    store.close()

    print(f"\n🦝 실행 종료 ({status}) — 비용 ${cost:.4f}")
    for item in result.get("approved", []):
        print(f"   📄 {item['note_path']}")
    for item in result.get("failures", []):
        print(f"   ⚠️  공고 {item['posting_index'] + 1} 실패: {item['reason'][:200]}")
    return 0 if status == "done" else 1


if __name__ == "__main__":
    sys.exit(main())
