"""Run lifecycle shared by the CLI and the server.

Starts a graph run, records its status, lists pending human reviews (read from
the checkpointer, so they survive a restart) and resumes them one by one.
"""

from __future__ import annotations

import logging
import secrets
import sqlite3
import threading
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.types import Command

from app.config import AppConfig
from app.events import EventBus, Subscriber
from app.graph.build import build_graph
from app.graph.nodes.common import Deps
from app.llm import CompletionFn, LLMClient
from app.privacy import mask, mask_profile, profile_names
from app.store import Store

logger = logging.getLogger(__name__)

StatusListener = Callable[[str], None]  # called with run_id after each status change


class UnknownInterrupt(Exception):
    """The interrupt id is not pending for this run."""


def new_run_id() -> str:
    return f"{datetime.now():%Y%m%d-%H%M%S}-{secrets.token_hex(2)}"


def final_status(values: dict[str, Any], total: int) -> str:
    saved = len(values.get("approved", []))
    if saved == total:
        return "done"
    return "partial" if saved else "failed"


class RunManager:
    def __init__(
        self,
        config: AppConfig,
        store: Store,
        data_dir: Path,
        notes_dir: Path,
        *,
        completion_fn: CompletionFn | None = None,
        subscribers: list[Subscriber] | None = None,
        bad_first_draft: dict[str, Any] | None = None,
    ) -> None:
        self.config = config
        self.store = store
        self.bus = EventBus(store, subscribers)
        self.llm = LLMClient(config, completion_fn=completion_fn)
        deps = Deps(config=config, llm=self.llm, bus=self.bus, store=store,
                    notes_dir=notes_dir, bad_first_draft=bad_first_draft)
        data_dir.mkdir(parents=True, exist_ok=True)
        self._cp_conn = sqlite3.connect(str(data_dir / "checkpoints.db"), check_same_thread=False)
        self.graph = build_graph(deps, checkpointer=SqliteSaver(self._cp_conn))
        self.status_listeners: list[StatusListener] = []
        self._run_locks: dict[str, threading.Lock] = {}
        self._threads: dict[str, threading.Thread] = {}
        self._guard = threading.Lock()

    # ---- starting and resuming -------------------------------------------------

    def create(self, request: str, postings: list[str]) -> tuple[str, dict[str, Any]]:
        """Register a run and build its (masked) initial state."""
        run_id = new_run_id()
        self.store.create_run(run_id, request)
        state = {
            "run_id": run_id,
            "request": mask(request, profile_names(self.config.profile)),
            "profile": mask_profile(self.config.profile),
            "postings": postings,
        }
        return run_id, state

    def invoke(self, run_id: str, graph_input: Any) -> dict[str, Any]:
        """Run the graph until it ends or pauses; one invocation per run at a time."""
        with self._lock_for(run_id):
            try:
                result = self.graph.invoke(graph_input, self._thread(run_id))
            except Exception as e:  # unexpected bug: keep the server alive, record it
                logger.exception("run %s crashed", run_id)
                self.bus.emit(run_id, "system", "error", "실행 중 예기치 못한 오류")
                self._set_status(run_id, "failed")
                raise RuntimeError(str(e)) from e
            if result.get("__interrupt__"):
                status = "waiting_human"
            else:
                status = final_status(result, len(self._values(run_id).get("postings", [])))
            self._set_status(run_id, status)
            return result

    def resume(self, run_id: str, interrupt_id: str, decision: dict[str, Any]) -> dict[str, Any]:
        self._prepare_resume(run_id, interrupt_id)
        return self.invoke(run_id, Command(resume={interrupt_id: decision}))

    def in_background(self, run_id: str, fn: Callable[[], Any]) -> None:
        def target() -> None:
            try:
                fn()
            except Exception:
                pass  # already recorded by invoke()

        thread = threading.Thread(target=target, name=f"run-{run_id}", daemon=True)
        with self._guard:
            self._threads[run_id] = thread
        thread.start()

    def start_background(self, request: str, postings: list[str]) -> str:
        run_id, state = self.create(request, postings)
        self.in_background(run_id, lambda: self.invoke(run_id, state))
        return run_id

    def resume_background(self, run_id: str, interrupt_id: str, decision: dict[str, Any]) -> None:
        self._prepare_resume(run_id, interrupt_id)
        self.in_background(
            run_id, lambda: self.invoke(run_id, Command(resume={interrupt_id: decision}))
        )

    def join(self, run_id: str, timeout: float | None = None) -> None:
        """Wait for the latest background invocation of a run (tests, shutdown)."""
        with self._guard:
            thread = self._threads.get(run_id)
        if thread:
            thread.join(timeout)

    # ---- reading ---------------------------------------------------------------

    def pending(self, run_id: str) -> list[dict[str, Any]]:
        snapshot = self.graph.get_state(self._thread(run_id))
        return [
            {"interrupt_id": i.id, **i.value}
            for task in snapshot.tasks
            for i in task.interrupts
        ]

    def summary(self, run_id: str) -> dict[str, Any] | None:
        run = self.store.get_run(run_id)
        if run is None:
            return None
        values = self._values(run_id)
        return {
            **run,
            "cost_usd": self.llm.tracker.spent(run_id) or run["cost_usd"],
            "postings": len(values.get("postings", [])),
            "approved": [
                {k: a[k] for k in ("posting_index", "agent", "approved_by", "note_path")}
                for a in values.get("approved", [])
            ],
            "failures": values.get("failures", []),
            "pending": self.pending(run_id) if run["status"] == "waiting_human" else [],
        }

    def close(self) -> None:
        self._cp_conn.close()

    # ---- helpers ---------------------------------------------------------------

    def _prepare_resume(self, run_id: str, interrupt_id: str) -> None:
        if interrupt_id not in {p["interrupt_id"] for p in self.pending(run_id)}:
            raise UnknownInterrupt(interrupt_id)
        # After a restart the in-memory tracker is empty: restore the spend so far.
        run = self.store.get_run(run_id)
        if run and self.llm.tracker.spent(run_id) == 0 and run["cost_usd"]:
            self.llm.tracker.add(run_id, run["cost_usd"])
        self._set_status(run_id, "running")

    def _values(self, run_id: str) -> dict[str, Any]:
        return self.graph.get_state(self._thread(run_id)).values or {}

    def _thread(self, run_id: str) -> dict[str, Any]:
        return {"configurable": {"thread_id": run_id}}

    def _lock_for(self, run_id: str) -> threading.Lock:
        with self._guard:
            return self._run_locks.setdefault(run_id, threading.Lock())

    def _set_status(self, run_id: str, status: str) -> None:
        self.store.update_run(run_id, status=status, cost_usd=self.llm.tracker.spent(run_id))
        for listener in self.status_listeners:
            listener(run_id)
