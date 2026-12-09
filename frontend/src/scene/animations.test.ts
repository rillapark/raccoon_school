import { describe, expect, it } from "vitest";
import sprites from "../generated/sprites.json";
import type { Action } from "../types";
import { ACTION_ANIM, animKey, frameIndex, lookFor } from "./animations";
import { COLS, DESKS, ROWS, buildFloor } from "./layout";

const ACTIONS: Action[] = [
  "idle", "thinking", "searching", "writing", "handoff",
  "review_pass", "review_reject", "waiting_human", "error", "done",
];

describe("SPEC §10: every action has its own animation", () => {
  it("maps all 10 actions to distinct animations", () => {
    expect(Object.keys(ACTION_ANIM).sort()).toEqual([...ACTIONS].sort());
    const anims = ACTIONS.map((a) => ACTION_ANIM[a]);
    expect(new Set(anims).size).toBe(ACTIONS.length);
  });

  it("only uses animations and frames that exist in the generated sheet", () => {
    for (const action of ACTIONS) {
      const anim = sprites.anims[ACTION_ANIM[action]];
      expect(anim, action).toBeDefined();
      for (const frame of anim.frames) expect(sprites.frames, `${action}:${frame}`).toContain(frame);
    }
  });

  it("gives distinct animations distinct frame sequences", () => {
    const sequences = ACTIONS.map((a) => sprites.anims[ACTION_ANIM[a]].frames.join(","));
    expect(new Set(sequences).size).toBe(ACTIONS.length);
  });
});

describe("sprite sheet rows", () => {
  it("has a look for every agent with a desk, plus a guest fallback", () => {
    for (const agent of Object.keys(DESKS)) expect(lookFor(agent)).toBe(agent);
    expect(lookFor("mock_interviewer")).toBe("guest");
    expect(animKey("mock_interviewer", "walk")).toBe("guest:walk");
  });

  it("computes frame indices row by row", () => {
    const n = sprites.frames.length;
    expect(frameIndex(sprites.agents[0], "stand")).toBe(0);
    expect(frameIndex(sprites.agents[1], "stand")).toBe(n);
    expect(frameIndex("reviewer", "put2")).toBe(sprites.agents.indexOf("reviewer") * n + n - 1);
  });
});

describe("floor map", () => {
  it("fills the whole canvas with known tiles", () => {
    const map = buildFloor();
    expect(map).toHaveLength(ROWS);
    for (const row of map) {
      expect(row).toHaveLength(COLS);
      for (const t of row) expect(t).toBeGreaterThanOrEqual(0), expect(t).toBeLessThan(sprites.tiles.length);
    }
  });
});
