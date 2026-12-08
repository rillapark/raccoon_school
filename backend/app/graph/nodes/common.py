"""Shared node helpers: dependencies, prompt loading, abort handling."""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from typing import Any

from pydantic import BaseModel

from app.config import AppConfig
from app.events import EventBus
from app.llm import LLMClient
from app.store import Store

logger = logging.getLogger(__name__)

PROMPTS_DIR = Path(__file__).resolve().parents[3] / "prompts"


@dataclass
class Deps:
    config: AppConfig
    llm: LLMClient
    bus: EventBus
    store: Store
    notes_dir: Path
    # Test hook (CLI --bad-first-draft): replaces each posting's first draft.
    bad_first_draft: dict[str, Any] | None = None


@cache
def _prompt_text(agent_id: str) -> str:
    return (PROMPTS_DIR / f"{agent_id}.md").read_text(encoding="utf-8")


def system_prompt(agent_id: str, schema: type[BaseModel]) -> str:
    """Prompt file + the output JSON schema generated from schemas.py."""
    schema_json = json.dumps(schema.model_json_schema(), ensure_ascii=False, indent=2)
    return f"{_prompt_text(agent_id)}\n```json\n{schema_json}\n```\n"


def to_json(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False, indent=2)


def abort(state: dict[str, Any], deps: Deps, agent: str, summary: str, reason: str) -> dict[str, Any]:
    """Emit an `error` event and end this posting's branch."""
    logger.error("[%s] %s: %s", agent, summary, reason)
    deps.bus.emit(state["run_id"], agent, "error", summary)
    return {
        "status": "aborted",
        "failures": [
            {"posting_index": state["posting_index"], "agent": agent, "reason": reason}
        ],
    }
