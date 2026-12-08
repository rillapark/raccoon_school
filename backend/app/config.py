"""Configuration loading: .env, config/agents.yaml, config/profile.yaml."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import yaml
from dotenv import load_dotenv
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)

REPO_ROOT = Path(__file__).resolve().parents[2]

# Agents whose output goes through the reviewer.
AUTHOR_AGENTS = ("job_analyst", "researcher", "planner")
REVIEWER_AGENT = "reviewer"


class Defaults(BaseModel):
    temperature: float = 0.3
    max_tokens: int = 4000
    num_retries: int = 2


class AgentEntry(BaseModel):
    model: str
    name: str | None = None
    temperature: float | None = None
    max_tokens: int | None = None


class DevOverride(BaseModel):
    enabled: bool = False
    model: str = ""


class Limits(BaseModel):
    max_review_retries: int = Field(default=2, ge=0)
    run_budget_usd: float = Field(default=1.0, gt=0)


class AgentsConfig(BaseModel):
    defaults: Defaults = Defaults()
    agents: dict[str, AgentEntry]
    dev_override: DevOverride = DevOverride()
    limits: Limits = Limits()


class ModelSettings(BaseModel):
    """Effective settings for one agent after defaults and dev_override."""

    agent_id: str
    name: str
    model: str
    temperature: float
    max_tokens: int
    num_retries: int

    @property
    def provider(self) -> str:
        return provider_of(self.model)


class AppConfig(BaseModel):
    agents_config: AgentsConfig
    profile: dict[str, Any]
    repo_root: Path

    @property
    def limits(self) -> Limits:
        return self.agents_config.limits

    def model_for(self, agent_id: str) -> ModelSettings:
        cfg = self.agents_config
        if agent_id not in cfg.agents:
            raise KeyError(f"agents.yaml에 '{agent_id}' 에이전트가 없습니다.")
        entry = cfg.agents[agent_id]
        model = cfg.dev_override.model if cfg.dev_override.enabled else entry.model
        return ModelSettings(
            agent_id=agent_id,
            name=entry.name or agent_id,
            model=model,
            temperature=entry.temperature if entry.temperature is not None else cfg.defaults.temperature,
            max_tokens=entry.max_tokens if entry.max_tokens is not None else cfg.defaults.max_tokens,
            num_retries=cfg.defaults.num_retries,
        )

    def display_name(self, agent_id: str) -> str:
        entry = self.agents_config.agents.get(agent_id)
        return (entry.name if entry and entry.name else agent_id)


def provider_of(model: str) -> str:
    """'openai/gpt-5.5' -> 'openai'. Models without a prefix return ''."""
    return model.split("/", 1)[0] if "/" in model else ""


def same_provider_conflicts(config: AppConfig) -> list[str]:
    """Author agents that share a provider with the reviewer."""
    if REVIEWER_AGENT not in config.agents_config.agents:
        return []
    reviewer = config.model_for(REVIEWER_AGENT).provider
    return [
        agent_id
        for agent_id in AUTHOR_AGENTS
        if agent_id in config.agents_config.agents
        and config.model_for(agent_id).provider == reviewer
    ]


def load_agents_config(path: Path) -> AgentsConfig:
    with path.open(encoding="utf-8") as f:
        return AgentsConfig.model_validate(yaml.safe_load(f))


def load_profile(config_dir: Path) -> dict[str, Any]:
    real = config_dir / "profile.yaml"
    example = config_dir / "profile.example.yaml"
    path = real if real.exists() else example
    if path is example:
        logger.warning("config/profile.yaml이 없어 profile.example.yaml을 사용합니다.")
    with path.open(encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def load_config(repo_root: Path = REPO_ROOT) -> AppConfig:
    load_dotenv(repo_root / ".env")
    config_dir = repo_root / "config"
    config = AppConfig(
        agents_config=load_agents_config(config_dir / "agents.yaml"),
        profile=load_profile(config_dir),
        repo_root=repo_root,
    )
    for agent_id in same_provider_conflicts(config):
        logger.warning(
            "검수관(reviewer)과 작성자 '%s'가 같은 provider(%s)를 사용합니다. "
            "교차 검수를 위해 다른 회사 모델을 권장합니다.",
            agent_id,
            config.model_for(agent_id).provider,
        )
    return config
