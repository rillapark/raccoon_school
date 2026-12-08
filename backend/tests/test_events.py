from app.events import Event, EventBus
from app.store import Store


def test_summary_is_cut_to_bubble_size():
    e = Event(run_id="r", agent="reviewer", action="writing", summary="가" * 60)
    assert len(e.summary) == 40 and e.summary.endswith("…")


def test_emit_saves_and_notifies_in_order():
    store = Store()
    seen: list[Event] = []
    bus = EventBus(store, [seen.append])
    bus.emit("r1", "job_analyst", "thinking", "읽는 중")
    bus.emit("r1", "job_analyst", "handoff", "검수 요청", target="reviewer")
    bus.emit("r2", "system", "done", "다른 실행")

    rows = store.list_events("r1")
    assert [r["action"] for r in rows] == ["thinking", "handoff"]
    assert rows[1]["target"] == "reviewer"
    assert [e.action for e in seen] == ["thinking", "handoff", "done"]
