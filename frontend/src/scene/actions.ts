import type { AcademyEvent } from "../types";
import { ACTION_ANIM } from "./animations";
import { SPOTS, besides, type Point } from "./layout";
import type { RaccoonSprite } from "./RaccoonSprite";

/** What an action may need from the scene besides the acting character. */
export interface StageContext {
  deskOf(agentId: string | null): Point | null;
  stamp(at: Point, pass: boolean): void;
  setLockerOpen(open: boolean): void;
}

/** docs/SPEC.md §10 — one animation per action (see animations.ts). */
export async function playAction(ctx: StageContext, sprite: RaccoonSprite, e: AcademyEvent): Promise<void> {
  sprite.clearTransient();
  if (e.action !== "waiting_human" && !sprite.isHome()) await sprite.goHome();
  const anim = ACTION_ANIM[e.action];

  switch (e.action) {
    case "idle": // dozing at the desk
      sprite.loop(anim);
      sprite.showFx("zzz");
      return;

    case "thinking":
      sprite.say("…");
      sprite.loop(anim);
      return;

    case "searching": // walk to the bookshelf and rummage
      sprite.say(e.summary);
      await sprite.walkTo(SPOTS.bookshelf);
      sprite.loop(anim);
      await sprite.pause(1200);
      await sprite.goHome();
      return;

    case "writing": // typing until the next event
      sprite.say(e.summary);
      sprite.loop(anim);
      return;

    case "handoff": { // carry the paper to the target's desk
      sprite.say(e.summary);
      const target = ctx.deskOf(e.target);
      if (!target) return;
      await sprite.walkTo(besides(target, sprite.home), true);
      await sprite.pause(300);
      await sprite.goHome();
      return;
    }

    case "review_pass":
    case "review_reject": { // stamp, and the mark lands on the author's desk
      sprite.say(e.summary);
      await sprite.once(anim);
      const target = ctx.deskOf(e.target);
      if (target) ctx.stamp(target, e.action === "review_pass");
      return;
    }

    case "waiting_human": // raise a hand in front of the blackboard
      sprite.say(e.summary);
      await sprite.walkTo(SPOTS.blackboard);
      sprite.loop(anim);
      return;

    case "error":
      sprite.say(e.summary);
      sprite.loop(anim);
      return;

    case "done": // put the note into 릴라씨's locker
      await sprite.walkTo(SPOTS.locker, true);
      ctx.setLockerOpen(true);
      await sprite.once(anim);
      ctx.setLockerOpen(false);
      sprite.say(e.summary);
      await sprite.goHome();
      return;
  }
}
