import logging
from pathlib import Path

import pytest

from app.config import REPO_ROOT, load_config, provider_of, same_provider_conflicts
from tests.conftest import AGENTS_YAML, make_repo


def test_loads_models_from_yaml(config):
    s = config.model_for("job_analyst")
    assert s.model == "openai/gpt-5.5"
    assert s.provider == "openai"
    assert s.temperature == 0.3 and s.max_tokens == 4000
    assert config.display_name("reviewer") == "검수관"
    assert config.limits.max_review_retries == 2


def test_per_agent_override(tmp_path: Path):
    agents = {**AGENTS_YAML, "agents": {**AGENTS_YAML["agents"]}}
    agents["agents"]["job_analyst"] = {"model": "openai/gpt-5.5", "temperature": 0.9}
    cfg = load_config(make_repo(tmp_path, agents))
    assert cfg.model_for("job_analyst").temperature == 0.9


def test_dev_override_replaces_every_model(tmp_path: Path):
    agents = {**AGENTS_YAML, "dev_override": {"enabled": True, "model": "ollama/qwen3"}}
    cfg = load_config(make_repo(tmp_path, agents))
    assert cfg.model_for("job_analyst").model == "ollama/qwen3"
    assert cfg.model_for("reviewer").model == "ollama/qwen3"


def test_warns_when_reviewer_shares_provider(tmp_path: Path, caplog):
    agents = {**AGENTS_YAML, "dev_override": {"enabled": True, "model": "ollama/qwen3"}}
    with caplog.at_level(logging.WARNING):
        cfg = load_config(make_repo(tmp_path, agents))
    assert same_provider_conflicts(cfg) == ["job_analyst"]
    assert "같은 provider" in caplog.text


def test_no_warning_for_cross_provider(config):
    assert same_provider_conflicts(config) == []


def test_unknown_agent_raises(config):
    with pytest.raises(KeyError):
        config.model_for("nobody")


def test_profile_falls_back_to_example(tmp_path: Path):
    make_repo(tmp_path)
    (tmp_path / "config" / "profile.yaml").unlink()
    (tmp_path / "config" / "profile.example.yaml").write_text("name: 예시\n", encoding="utf-8")
    assert load_config(tmp_path).profile == {"name": "예시"}


def test_provider_of():
    assert provider_of("anthropic/claude-sonnet-5-5") == "anthropic"
    assert provider_of("gpt-5.5") == ""


def test_real_repo_config_is_valid():
    cfg = load_config(REPO_ROOT)
    for agent_id in cfg.agents_config.agents:
        assert "/" in cfg.model_for(agent_id).model
    assert same_provider_conflicts(cfg) == []
