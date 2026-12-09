import sprites from "../generated/sprites.json";
import type { Action } from "../types";

export type AnimName = keyof typeof sprites.anims;

/** docs/SPEC.md §10: each action has its own animation. */
export const ACTION_ANIM: Record<Action, AnimName> = {
  idle: "sleep",
  thinking: "think",
  searching: "rummage",
  writing: "type",
  handoff: "carry",
  review_pass: "stampPass",
  review_reject: "stampReject",
  waiting_human: "raise",
  error: "sweat",
  done: "put",
};

/** Spritesheet row for an agent; unknown agents wear the "guest" look. */
export function lookFor(agentId: string): string {
  return sprites.agents.includes(agentId) ? agentId : "guest";
}

export function animKey(agentId: string, anim: AnimName): string {
  return `${lookFor(agentId)}:${anim}`;
}

/** Frame index of a named frame in an agent's row. */
export function frameIndex(agentId: string, frame: string): number {
  const row = sprites.agents.indexOf(lookFor(agentId));
  return row * sprites.frames.length + sprites.frames.indexOf(frame);
}
