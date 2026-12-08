"""Shared fixtures. Default tests never call real APIs."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import litellm
import pytest
import yaml

from app.config import AppConfig, load_config

AGENTS_YAML: dict[str, Any] = {
    "defaults": {"temperature": 0.3, "max_tokens": 4000, "num_retries": 0},
    "agents": {
        "job_analyst": {"name": "공고분석관", "model": "openai/gpt-5.5"},
        "reviewer": {"name": "검수관", "model": "anthropic/claude-sonnet-5-5"},
    },
    "dev_override": {"enabled": False, "model": "ollama/qwen3"},
    "limits": {"max_review_retries": 2, "run_budget_usd": 1.0},
}

PROFILE: dict[str, Any] = {
    "name": "릴라",
    "current_role": "데이터 분석가 (연락처: rilla@example.com, 010-1234-5678)",
    "years_of_experience": 3,
    "skills": ["Python", "SQL"],
    "projects": ["릴라의 매출 대시보드"],
    "target_roles": ["반도체 데이터 분석"],
    "target_companies": [],
}


def make_repo(root: Path, agents: dict[str, Any] | None = None) -> Path:
    (root / "config").mkdir(parents=True, exist_ok=True)
    (root / "config" / "agents.yaml").write_text(
        yaml.safe_dump(agents or AGENTS_YAML, allow_unicode=True), encoding="utf-8"
    )
    (root / "config" / "profile.yaml").write_text(
        yaml.safe_dump(PROFILE, allow_unicode=True), encoding="utf-8"
    )
    return root


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    return make_repo(tmp_path)


@pytest.fixture
def config(repo: Path) -> AppConfig:
    return load_config(repo)


class MockCompletion:
    """Stands in for litellm.completion using LiteLLM's own mock_response.

    `responses` maps agent model -> list of reply texts, or is a plain list
    consumed in call order. Usage and cost are filled in by LiteLLM.
    """

    def __init__(self, responses: list[str] | dict[str, list[str]]) -> None:
        self.responses = responses
        self.calls: list[dict[str, Any]] = []

    def __call__(self, **kwargs: Any) -> Any:
        self.calls.append(kwargs)
        if isinstance(self.responses, dict):
            reply = self.responses[kwargs["model"]].pop(0)
        else:
            reply = self.responses.pop(0)
        return litellm.completion(
            model=kwargs["model"], messages=kwargs["messages"], mock_response=reply
        )

    def calls_for(self, model: str) -> list[dict[str, Any]]:
        return [c for c in self.calls if c["model"] == model]
