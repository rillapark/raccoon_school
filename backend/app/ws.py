"""WebSocket fan-out. Events are emitted from graph worker threads, so
publish() hands messages to the server's event loop thread-safely."""

from __future__ import annotations

import asyncio
import threading
from typing import Any

Message = dict[str, Any]


class ConnectionHub:
    def __init__(self) -> None:
        self._loop: asyncio.AbstractEventLoop | None = None
        self._queues: dict[str, set[asyncio.Queue[Message]]] = {}
        self._lock = threading.Lock()

    def bind_loop(self, loop: asyncio.AbstractEventLoop) -> None:
        self._loop = loop

    def subscribe(self, run_id: str) -> asyncio.Queue[Message]:
        queue: asyncio.Queue[Message] = asyncio.Queue()
        with self._lock:
            self._queues.setdefault(run_id, set()).add(queue)
        return queue

    def unsubscribe(self, run_id: str, queue: asyncio.Queue[Message]) -> None:
        with self._lock:
            subs = self._queues.get(run_id, set())
            subs.discard(queue)
            if not subs:
                self._queues.pop(run_id, None)

    def publish(self, run_id: str, message: Message) -> None:
        loop = self._loop
        if loop is None or loop.is_closed():
            return
        with self._lock:
            queues = list(self._queues.get(run_id, ()))
        for queue in queues:
            loop.call_soon_threadsafe(queue.put_nowait, message)
