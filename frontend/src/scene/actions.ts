import type { AcademyEvent } from "../types";
import type { AgentSprite } from "./AgentSprite";
import { SPOTS, besides, type Point } from "./layout";

/** What an action may need from the scene besides the acting character. */
export interface StageContext {
  deskOf(agentId: string | null): Point | null;
  stamp(at: Point, pass: boolean): void;
}

/** docs/SPEC.md §10 mapping, drawn with shapes for Phase 2. */
export async function playAction(ctx: StageContext, sprite: AgentSprite, e: AcademyEvent): Promise<void> {
  sprite.clearTransient();
  if (e.action !== "waiting_human" && !sprite.isHome()) await sprite.goHome();

  switch (e.action) {
    case "idle":
      sprite.setIcon("Zzz");
      return;

    case "thinking":
      sprite.say("…");
      return;

    case "searching":
      sprite.say(e.summary);
      await sprite.walkTo(SPOTS.bookshelf);
      await sprite.shake();
      await sprite.goHome();
      return;

    case "writing":
      sprite.say(e.summary);
      await sprite.typing();
      return;

    case "handoff": {
      const target = ctx.deskOf(e.target);
      sprite.say(e.summary);
      if (!target) return;
      sprite.carryPaper(true);
      await sprite.walkTo(besides(target));
      sprite.carryPaper(false);
      await sprite.goHome();
      return;
    }

    case "review_pass":
    case "review_reject": {
      const pass = e.action === "review_pass";
      sprite.say(e.summary);
      await sprite.shake();
      const target = ctx.deskOf(e.target);
      if (target) ctx.stamp(target, pass);
      return;
    }

    case "waiting_human":
      sprite.setIcon("✋");
      sprite.say(e.summary);
      await sprite.walkTo(SPOTS.blackboard);
      return;

    case "error":
      sprite.setIcon("💦");
      sprite.setAlert(true);
      sprite.say(e.summary);
      return;

    case "done":
      sprite.carryPaper(true);
      await sprite.walkTo(SPOTS.locker);
      sprite.carryPaper(false);
      sprite.say(e.summary);
      await sprite.goHome();
      return;
  }
}
