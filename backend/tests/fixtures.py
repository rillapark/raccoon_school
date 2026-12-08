"""Canned model replies for graph/CLI tests."""

import json

GOOD_ANALYSIS = {
    "company": "가상반도체",
    "position": "공정 데이터 분석가",
    "must_have": ["Python", "SQL", "통계 기반 공정 데이터 분석"],
    "nice_to_have": ["반도체 공정 이해"],
    "keywords": ["수율", "SPC", "Python"],
    "gaps": [
        {"skill": "SPC", "evidence": '"SPC 기반 공정 모니터링 경험"', "priority": "high"},
        {"skill": "반도체 공정 이해", "evidence": '"반도체 공정 이해 우대"', "priority": "medium"},
    ],
}

BAD_ANALYSIS = {
    "company": "가상반도체",
    "position": "공정 데이터 분석가",
    "must_have": ["박사 학위", "10년 경력"],
    "nice_to_have": [],
    "keywords": [],
    "gaps": [{"skill": "양자컴퓨팅", "evidence": "", "priority": "high"}],
}

PASS_REVIEW = {"verdict": "pass", "score": 88, "issues": [], "fix_instructions": ""}

REJECT_REVIEW = {
    "verdict": "reject",
    "score": 40,
    "issues": [
        {"type": "no_source", "location": "gaps[0].evidence", "comment": "근거 인용이 비어 있음"}
    ],
    "fix_instructions": "gaps[0]을 삭제하고 공고 문장을 인용해 SPC 갭을 추가하세요.",
}

POSTING = """[가상반도체] 공정 데이터 분석가 채용
자격요건: Python, SQL 능숙자. SPC 기반 공정 모니터링 경험.
우대사항: 반도체 공정 이해 우대."""


def j(data) -> str:
    return json.dumps(data, ensure_ascii=False)
