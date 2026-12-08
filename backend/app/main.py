"""FastAPI app: REST routes + WebSocket event stream (docs/SPEC.md §9).

Run: uv run uvicorn app.main:create_app --factory --reload
Without API keys: RACCOON_MOCK_LLM=1 uv run uvicorn app.main:create_app --factory
"""

from __future__ import annotations

import asyncio
import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, AsyncIterator, Literal

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from pydantic import BaseModel, Field, ValidationError, field_validator

from app.config import REPO_ROOT, AppConfig, load_config
from app.events import Event
from app.llm import CompletionFn
from app.mock_llm import mock_completion, use_mock_model
from app.runner import RunManager, UnknownInterrupt
from app.schemas import JobAnalysis
from app.store import Store
from app.ws import ConnectionHub

DEFAULT_REQUEST = "이 채용공고를 분석하고 내 프로필과 비교해서 부족한 점을 알려줘."


class RunRequest(BaseModel):
    request: str = DEFAULT_REQUEST
    postings: list[str] = Field(min_length=1)

    @field_validator("postings")
    @classmethod
    def _non_empty(cls, v: list[str]) -> list[str]:
        cleaned = [p.strip() for p in v if p.strip()]
        if not cleaned:
            raise ValueError("공고가 비어 있습니다.")
        return cleaned


class ApproveRequest(BaseModel):
    interrupt_id: str
    action: Literal["approve", "edit", "abort"]
    draft: dict[str, Any] | None = None


def event_message(event: dict[str, Any]) -> dict[str, Any]:
    return {"type": "event", "event": event}


def create_app(
    *,
    repo_root: Path = REPO_ROOT,
    config: AppConfig | None = None,
    completion_fn: CompletionFn | None = None,
    data_dir: Path | None = None,
    notes_dir: Path | None = None,
) -> FastAPI:
    config = config or load_config(repo_root)
    mock = completion_fn is None and os.environ.get("RACCOON_MOCK_LLM") == "1"
    if mock:
        config = use_mock_model(config)
        completion_fn = mock_completion(float(os.environ.get("RACCOON_MOCK_DELAY", "1.5")))

    data_dir = data_dir or repo_root / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    store = Store(data_dir / "academy.db")
    hub = ConnectionHub()
    runner = RunManager(
        config, store, data_dir, notes_dir or repo_root / "notes",
        completion_fn=completion_fn,
        subscribers=[lambda e: hub.publish(e.run_id, event_message(e.model_dump(mode="json")))],
    )
    runner.status_listeners.append(
        lambda run_id: hub.publish(run_id, {"type": "run", "run": runner.summary(run_id)})
    )

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        hub.bind_loop(asyncio.get_running_loop())
        yield
        runner.close()
        store.close()

    app = FastAPI(title="너구리 이직사관학교", lifespan=lifespan)
    app.state.runner = runner
    app.state.mock = mock

    def run_or_404(run_id: str) -> dict[str, Any]:
        summary = runner.summary(run_id)
        if summary is None:
            raise HTTPException(404, "실행을 찾을 수 없습니다.")
        return summary

    @app.get("/agents")
    def agents() -> dict[str, Any]:
        return {
            "mock": mock,
            "agents": [
                {"id": a, "name": config.display_name(a), "model": config.model_for(a).model}
                for a in config.agents_config.agents
            ],
        }

    @app.post("/runs")
    def start_run(body: RunRequest) -> dict[str, str]:
        return {"run_id": runner.start_background(body.request, body.postings)}

    @app.get("/runs")
    def list_runs() -> list[dict[str, Any]]:
        return store.list_runs()

    @app.get("/runs/{run_id}")
    def get_run(run_id: str) -> dict[str, Any]:
        return run_or_404(run_id)

    @app.get("/runs/{run_id}/events")
    def get_events(run_id: str) -> list[dict[str, Any]]:
        run_or_404(run_id)
        return [Event.model_validate(e).model_dump(mode="json") for e in store.list_events(run_id)]

    @app.post("/runs/{run_id}/approve", status_code=202)
    def approve(run_id: str, body: ApproveRequest) -> dict[str, bool]:
        run_or_404(run_id)
        decision: dict[str, Any] = {"action": body.action}
        if body.action == "edit":
            try:
                decision["draft"] = JobAnalysis.model_validate(body.draft).model_dump()
            except ValidationError as e:
                raise HTTPException(422, f"수정본이 스키마와 맞지 않습니다: {e}") from e
        try:
            runner.resume_background(run_id, body.interrupt_id, decision)
        except UnknownInterrupt as e:
            raise HTTPException(409, "이미 처리됐거나 없는 승인 요청입니다.") from e
        return {"ok": True}

    @app.websocket("/ws/runs/{run_id}")
    async def stream(websocket: WebSocket, run_id: str) -> None:
        await websocket.accept()
        if store.get_run(run_id) is None:
            await websocket.close(code=4404, reason="unknown run")
            return
        queue = hub.subscribe(run_id)  # subscribe first so nothing falls in the gap
        sent: set[str] = set()

        async def pump() -> None:
            for row in store.list_events(run_id):  # catch-up, then live
                event = Event.model_validate(row).model_dump(mode="json")
                sent.add(event["id"])
                await websocket.send_json(event_message(event))
            await websocket.send_json({"type": "run", "run": runner.summary(run_id)})
            while True:
                message = await queue.get()
                if message["type"] == "event":
                    if message["event"]["id"] in sent:
                        continue
                    sent.add(message["event"]["id"])
                await websocket.send_json(message)

        async def watch_disconnect() -> None:
            while (await websocket.receive())["type"] != "websocket.disconnect":
                pass

        tasks = [asyncio.create_task(pump()), asyncio.create_task(watch_disconnect())]
        try:
            await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        except WebSocketDisconnect:
            pass
        finally:
            for task in tasks:
                task.cancel()
            hub.unsubscribe(run_id, queue)

    return app
