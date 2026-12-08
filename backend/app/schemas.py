"""Pydantic output schemas for every agent (docs/SPEC.md §5)."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class Gap(BaseModel):
    skill: str
    evidence: str = Field(description="공고의 어느 문장 때문에 필요한지 (공고 문장 인용)")
    priority: Literal["high", "medium", "low"]


class JobAnalysis(BaseModel):
    company: str
    position: str
    must_have: list[str]
    nice_to_have: list[str]
    keywords: list[str]
    gaps: list[Gap] = Field(description="프로필 대비 부족한 점")


class Claim(BaseModel):
    text: str
    source_url: str = Field(description="비어 있으면 검수관이 반려")


class ResearchNote(BaseModel):
    topic: str
    summary: str
    claims: list[Claim]


class ProjectPlan(BaseModel):
    title: str
    closes_gaps: list[str]
    dataset: str = Field(description="이름 + URL + 라이선스")
    steps: list[str]
    duration_weeks: int
    deliverables: list[str]
    interview_points: list[str]


class Issue(BaseModel):
    type: Literal["no_source", "exaggeration", "mismatch", "format", "other"]
    location: str
    comment: str


class Review(BaseModel):
    verdict: Literal["pass", "reject"]
    score: int = Field(ge=0, le=100)
    issues: list[Issue]
    fix_instructions: str = Field(description="반려 시 작성자에게 줄 구체적인 수정 지시")


class TaskPlan(BaseModel):
    tasks: list[dict[str, Any]]  # {agent_id, instruction, depends_on[]} — Phase 4
