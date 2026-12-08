"""End-to-end CLI run with mocked models (no real API calls)."""

import json
import sqlite3

from app.cli import main, read_postings
from tests.conftest import MockCompletion
from tests.fixtures import BAD_ANALYSIS, GOOD_ANALYSIS, PASS_REVIEW, POSTING, REJECT_REVIEW, j

ANALYST = "openai/gpt-5.5"
REVIEWER = "anthropic/claude-sonnet-5-5"


def run_cli(repo, tmp_path, mock, *extra, inputs=()):
    postings = tmp_path / "postings.txt"
    postings.write_text(POSTING, encoding="utf-8")
    answers = iter(inputs)
    code = main(
        ["--postings", str(postings), "--request", "릴라(rilla@example.com)입니다. 분석해줘", *extra],
        completion_fn=mock, input_fn=lambda _: next(answers), repo_root=repo,
    )
    return code, sorted((repo / "notes").rglob("*.md"))


def test_cli_saves_markdown_and_masks_personal_data(repo, tmp_path):
    mock = MockCompletion({ANALYST: [j(GOOD_ANALYSIS)], REVIEWER: [j(PASS_REVIEW)]})
    code, notes = run_cli(repo, tmp_path, mock)

    assert code == 0 and len(notes) == 1
    assert "갭 분석" in notes[0].read_text(encoding="utf-8")
    sent = json.dumps([c["messages"] for c in mock.calls], ensure_ascii=False)
    for secret in ("릴라", "rilla@example.com", "010-1234-5678"):
        assert secret not in sent
    assert "[이름]" in sent and "[이메일]" in sent and "[전화번호]" in sent

    db = sqlite3.connect(repo / "data" / "academy.db")
    status, cost = db.execute("SELECT status, cost_usd FROM runs").fetchone()
    assert status == "done" and cost > 0
    assert db.execute("SELECT COUNT(*) FROM events").fetchone()[0] == 7


def test_cli_bad_first_draft_then_human_approval(repo, tmp_path):
    bad = tmp_path / "bad.json"
    bad.write_text(j(BAD_ANALYSIS), encoding="utf-8")
    mock = MockCompletion({ANALYST: [j(BAD_ANALYSIS)] * 2, REVIEWER: [j(REJECT_REVIEW)] * 3})
    code, notes = run_cli(repo, tmp_path, mock, "--bad-first-draft", str(bad), inputs=["9", "1"])

    assert code == 0 and len(notes) == 1
    assert "사람 승인" in notes[0].read_text(encoding="utf-8")


def test_read_postings_splits_on_separator(tmp_path):
    f = tmp_path / "p.txt"
    f.write_text("공고 A\n---\n공고 B\n  ---  \n\n", encoding="utf-8")
    assert read_postings(f) == ["공고 A", "공고 B"]
