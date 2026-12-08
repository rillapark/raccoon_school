import { afterEach, describe, expect, it, vi } from "vitest";
import { ActionQueue, realSleep } from "./queue";

afterEach(() => vi.useRealTimers());

describe("ActionQueue", () => {
  it("plays items in order, one at a time", async () => {
    const log: string[] = [];
    const q = new ActionQueue<string>(async (item) => {
      log.push(`start ${item}`);
      await Promise.resolve();
      log.push(`end ${item}`);
    }, 0, async () => {});
    q.push("a");
    q.push("b");
    q.push("c");
    await q.whenIdle();
    expect(log).toEqual(["start a", "end a", "start b", "end b", "start c", "end c"]);
  });

  it("keeps every action on screen for at least minMs / speed", async () => {
    vi.useFakeTimers();
    const started: number[] = [];
    const q = new ActionQueue<number>(async () => void started.push(Date.now()), 1000, realSleep);
    const t0 = Date.now();
    q.push(1);
    q.push(2);
    q.push(3);
    await vi.advanceTimersByTimeAsync(3000);
    expect(started.map((t) => t - t0)).toEqual([0, 1000, 2000]);

    q.speed = 4;
    started.length = 0;
    const t1 = Date.now();
    q.push(4);
    q.push(5);
    await vi.advanceTimersByTimeAsync(500);
    expect(started.map((t) => t - t1)).toEqual([0, 250]);
  });

  it("waits for slow animations longer than minMs", async () => {
    vi.useFakeTimers();
    const ends: number[] = [];
    const q = new ActionQueue<number>(async () => {
      await realSleep(1500);
      ends.push(Date.now());
    }, 1000, realSleep);
    const t0 = Date.now();
    q.push(1);
    q.push(2);
    await vi.advanceTimersByTimeAsync(3000);
    expect(ends.map((t) => t - t0)).toEqual([1500, 3000]);
  });

  it("clear() drops pending items and accepts new ones", async () => {
    const played: string[] = [];
    let release!: () => void;
    const gate = new Promise<void>((r) => (release = r));
    const q = new ActionQueue<string>(async (item) => {
      played.push(item);
      if (item === "old-1") await gate;
    }, 0, async () => {});
    q.push("old-1");
    q.push("old-2");
    q.clear();
    q.push("new-1");
    release();
    await q.whenIdle();
    expect(played).toEqual(["old-1", "new-1"]);
  });

  it("keeps going after an animation throws", async () => {
    vi.spyOn(console, "error").mockImplementation(() => {});
    const played: string[] = [];
    const q = new ActionQueue<string>(async (item) => {
      played.push(item);
      if (item === "bad") throw new Error("boom");
    }, 0, async () => {});
    q.push("bad");
    q.push("good");
    await q.whenIdle();
    expect(played).toEqual(["bad", "good"]);
  });
});

describe("ActionQueue catch-up", () => {
  it("plays at double speed while the backlog is long", async () => {
    const speeds: number[] = [];
    const q = new ActionQueue<number>(async (_item, speed) => void speeds.push(speed), 0, async () => {});
    for (let i = 0; i < 6; i++) q.push(i);
    await q.whenIdle();
    // item 0 starts alone (1x); items 1 and 2 start with 5 and 4 waiting (2x); the rest 1x
    expect(speeds).toEqual([1, 2, 2, 1, 1, 1]);
  });
});
