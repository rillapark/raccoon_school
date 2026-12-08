import Phaser from "phaser";
import { applyEvent, boardLines, initialBoard, type BoardState } from "../board";
import { ActionQueue } from "../queue";
import type { AcademyEvent, AgentInfo } from "../types";
import { AgentSprite } from "./AgentSprite";
import { playAction, type StageContext } from "./actions";
import { AGENT_COLORS, AREAS, DESK_SIZE, HEIGHT, WIDTH, deskFor, type Area, type Point } from "./layout";

const FONT = '"Noto Sans KR", "Apple SD Gothic Neo", "Malgun Gothic", sans-serif';
const SYSTEM = "system";
const MIN_ACTION_MS = 1200;

/**
 * The classroom. It only moves when an event arrives (CLAUDE.md rule 4):
 * each character has its own queue; "system" events update the blackboard.
 */
export class ClassroomScene extends Phaser.Scene implements StageContext {
  readonly ready: Promise<void>;
  private resolveReady!: () => void;
  private agents: AgentInfo[] = [];
  private names: Record<string, string> = { system: "시스템" };
  private sprites = new Map<string, AgentSprite>();
  private queues = new Map<string, ActionQueue<AcademyEvent>>();
  private seen = new Set<string>();
  private board: BoardState = initialBoard();
  private boardText!: Phaser.GameObjects.Text;
  private stamps!: Phaser.GameObjects.Container;
  private speed = 1;

  constructor() {
    super("classroom");
    this.ready = new Promise((resolve) => (this.resolveReady = resolve));
  }

  init(data: { agents: AgentInfo[] }): void {
    this.agents = data.agents ?? [];
    for (const a of this.agents) this.names[a.id] = a.name;
  }

  create(): void {
    this.cameras.main.setBackgroundColor("#2b2640");
    this.drawFloor();
    Object.values(AREAS).forEach((area) => this.drawArea(area));
    this.agents.forEach((a, i) => this.drawDesk(a.id, i));
    this.boardText = this.add
      .text(AREAS.blackboard.x + 14, AREAS.blackboard.y + 30, "", { fontFamily: FONT, fontSize: "14px", color: "#e8f5e9", lineSpacing: 6 })
      .setDepth(1);
    this.stamps = this.add.container(0, 0).setDepth(5);
    this.agents.forEach((a, i) => {
      const sprite = new AgentSprite(this, deskFor(a.id, i), AGENT_COLORS[a.id] ?? 0x9ca3af, a.name, a.model);
      this.sprites.set(a.id, sprite);
    });
    this.renderBoard();
    this.resolveReady();
  }

  // ---- event intake ------------------------------------------------------------

  handle(e: AcademyEvent): void {
    if (this.seen.has(e.id)) return; // the socket resends history on reconnect
    this.seen.add(e.id);
    const key = this.sprites.has(e.agent) ? e.agent : SYSTEM;
    this.queueFor(key).push(e);
  }

  setSpeed(speed: number): void {
    this.speed = speed;
    this.queues.forEach((q) => (q.speed = speed));
  }

  reset(): void {
    this.queues.forEach((q) => q.clear());
    this.tweens.killAll();
    this.sprites.forEach((s) => s.resetAll());
    this.stamps.removeAll(true);
    this.seen.clear();
    this.board = initialBoard();
    this.renderBoard();
  }

  // ---- StageContext ------------------------------------------------------------

  deskOf(agentId: string | null): Point | null {
    return (agentId && this.sprites.get(agentId)?.home) || null;
  }

  stamp(at: Point, pass: boolean): void {
    const color = pass ? 0x22c55e : 0xef4444;
    const x = at.x + 34;
    const y = at.y + DESK_SIZE.offsetY;
    const box = this.add.rectangle(0, 0, 46, 30, color, 0.9).setStrokeStyle(2, 0xffffff);
    const label = this.add
      .text(0, 0, pass ? "통과" : "반려", { fontFamily: FONT, fontSize: "13px", color: "#ffffff", fontStyle: "bold" })
      .setOrigin(0.5);
    const stamp = this.add.container(x, y, [box, label]).setAngle(-12).setScale(1.8).setAlpha(0);
    this.stamps.add(stamp);
    this.tweens.add({ targets: stamp, scale: 1, alpha: 1, duration: 180 / this.speed, ease: "Back.easeOut" });
    this.tweens.add({
      targets: stamp, alpha: 0, delay: 2800 / this.speed, duration: 500 / this.speed,
      onComplete: () => stamp.destroy(),
    });
  }

  // ---- internals ---------------------------------------------------------------

  private queueFor(key: string): ActionQueue<AcademyEvent> {
    let queue = this.queues.get(key);
    if (!queue) {
      queue = new ActionQueue((e, speed) => this.play(key, e, speed), MIN_ACTION_MS);
      queue.speed = this.speed;
      this.queues.set(key, queue);
    }
    return queue;
  }

  private async play(key: string, e: AcademyEvent, speed: number): Promise<void> {
    if (key === SYSTEM) {
      // run-level events (e.g. "실행 종료") wait until the characters catch up
      await Promise.all([...this.queues].filter(([k]) => k !== SYSTEM).map(([, q]) => q.whenIdle()));
    }
    this.board = applyEvent(this.board, e, this.names);
    this.renderBoard();
    const sprite = this.sprites.get(key);
    if (sprite) {
      sprite.speed = speed;
      await playAction(this, sprite, e);
    } else if (e.action === "review_reject" || e.action === "review_pass") {
      const target = this.deskOf(e.target); // e.g. a human discarding a draft
      if (target) this.stamp(target, e.action === "review_pass");
    }
  }

  private renderBoard(): void {
    this.boardText?.setText(boardLines(this.board));
  }

  private drawFloor(): void {
    const g = this.add.graphics();
    g.lineStyle(1, 0x3a3452, 1);
    for (let x = 0; x <= WIDTH; x += 40) g.lineBetween(x, 0, x, HEIGHT);
    for (let y = 0; y <= HEIGHT; y += 40) g.lineBetween(0, y, WIDTH, y);
  }

  private drawArea(area: Area): void {
    this.add.rectangle(area.x, area.y, area.w, area.h, area.color).setOrigin(0).setStrokeStyle(2, 0x8a82b0);
    this.add.text(area.x + 8, area.y + 6, area.label, { fontFamily: FONT, fontSize: "12px", color: "#d8d4ec" });
  }

  private drawDesk(agentId: string, index: number): void {
    const p = deskFor(agentId, index);
    this.add
      .rectangle(p.x, p.y + DESK_SIZE.offsetY, DESK_SIZE.w, DESK_SIZE.h, 0x7c5a3a)
      .setStrokeStyle(2, 0x4a3426);
  }
}
