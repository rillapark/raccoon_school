"""Real API calls. Excluded by default; run with `uv run pytest -m live` (needs .env keys)."""

import pytest

from app.config import load_config
from app.events import EventBus
from app.graph.build import build_graph
from app.graph.nodes.common import Deps
from app.llm import LLMClient
from app.privacy import mask_profile
from app.store import Store
from tests.fixtures import POSTING


@pytest.mark.live
def test_real_models_complete_one_posting(tmp_path):
    config = load_config()
    store = Store()
    deps = Deps(config=config, llm=LLMClient(config), bus=EventBus(store), store=store,
                notes_dir=tmp_path / "notes")
    result = build_graph(deps).invoke({
        "run_id": "live", "request": "분석해줘",
        "profile": mask_profile(config.profile), "postings": [POSTING],
    })
    actions = [e["action"] for e in store.list_events("live")]
    assert "error" not in actions, result.get("failures")
    assert result["cost_usd"] < config.limits.run_budget_usd
    # pass → saved, or limit reached → waiting for a human (no checkpointer → ends at interrupt)
    assert result.get("approved") or "waiting_human" in actions
