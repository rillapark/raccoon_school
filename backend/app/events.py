"""Event schema and EventBus — the only input the pixel classroom reacts to."""

from __future__ import annotations

import threading
import uuid
from datetime import datetime, timezone
from typing import Callable, Literal

from pydantic import BaseModel, Field, field_validator

from app.store import Store

SUMMARY_MAX = 40

Action = Literal[
    "idle", "thinking", "searching", "writing",
    "handoff", "review_pass", "review_reject",
    "waiting_human", "error", "done",
]


class Event(BaseModel):
    id: str = Field(default_factory=lambda: uuid.uuid4().hex)
    ts: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    run_id: str
    agent: str  # agent_id or "system"
    action: Action
    target: str | None = None
    summary: str  # speech bubble, Korean, <= 40 chars
    tokens: int | None = None
    cost_usd: float | None = None

    @field_validator("summary")
    @classmethod
    def _fit_bubble(cls, v: str) -> str:
        v = " ".join(v.split())
        return v if len(v) <= SUMMARY_MAX else v[: SUMMARY_MAX - 1] + "…"


Subscriber = Callable[[Event], None]


class EventBus:
    """emit() stores the event in SQLite, then fans it out to subscribers.

    Phase 1 subscribers: console printer. Phase 2 adds WebSocket senders.
    """

    def __init__(self, store: Store, subscribers: list[Subscriber] | None = None) -> None:
        self.store = store
        self.subscribers: list[Subscriber] = list(subscribers or [])
        self._lock = threading.Lock()

    def subscribe(self, fn: Subscriber) -> None:
        self.subscribers.append(fn)

    def emit(
        self,
        run_id: str,
        agent: str,
        action: Action,
        summary: str,
        *,
        target: str | None = None,
        tokens: int | None = None,
        cost_usd: float | None = None,
    ) -> Event:
        event = Event(
            run_id=run_id, agent=agent, action=action, summary=summary,
            target=target, tokens=tokens, cost_usd=cost_usd,
        )
        with self._lock:  # keep DB order == delivery order across branches
            self.store.save_event({**event.model_dump(), "ts": event.ts.isoformat()})
            for fn in self.subscribers:
                fn(event)
        return event


ICONS: dict[str, str] = {
    "idle": "💤", "thinking": "💭", "searching": "🔎", "writing": "✍️",
    "handoff": "📨", "review_pass": "✅", "review_reject": "❌",
    "waiting_human": "🙋", "error": "💦", "done": "📥",
}


def console_printer(names: dict[str, str] | None = None) -> Subscriber:
    names = names or {}

    def _print(event: Event) -> None:
        who = names.get(event.agent, event.agent)
        to = f" → {names.get(event.target, event.target)}" if event.target else ""
        extra = ""
        if event.tokens is not None:
            extra = f"  ({event.tokens} tok, ${event.cost_usd or 0:.4f})"
        stamp = event.ts.astimezone().strftime("%H:%M:%S")
        print(f"[{stamp}] {ICONS.get(event.action, '•')} {who}{to}: {event.summary}{extra}", flush=True)

    return _print
