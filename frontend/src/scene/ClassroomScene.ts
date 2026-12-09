import Phaser from "phaser";
import { applyEvent, boardLines, initialBoard, type BoardState } from "../board";
import sprites from "../generated/sprites.json";
import { ActionQueue } from "../queue";
import type { AcademyEvent, AgentInfo } from "../types";
import { playAction, type StageContext } from "./actions";
import { frameIndex } from "./animations";
import { DEPTH, FONT, RaccoonSprite } from "./RaccoonSprite";
import { DESK_DROP, FURNITURE, LABELS, SCALE, buildFloor, deskFor, type Point } from "./layout";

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
  private sprites = new Map<string, RaccoonSprite>();
  private queues = new Map<string, ActionQueue<AcademyEvent>>();
  private seen = new Set<string>();
  private board: BoardState = initialBoard();
  private boardText!: Phaser.GameObjects.Text;
  private locker!: Phaser.GameObjects.Sprite;
  private stamps!: Phaser.GameObjects.Group;
  private speed = 1;

  constructor() {
    super("classroom");
    this.ready = new Promise((resolve) => (this.resolveReady = resolve));
  }

  init(data: { agents: AgentInfo[] }): void {
    this.agents = data.agents ?? [];
    for (const a of this.agents) this.names[a.id] = a.name;
  }

  preload(): void {
    const size = sprites.frameSize;
    this.load.spritesheet("raccoons", "assets/raccoons.png", { frameWidth: size, frameHeight: size });
    this.load.spritesheet("fx", "assets/fx.png", { frameWidth: 16, frameHeight: 16 });
    this.load.spritesheet("locker", "assets/locker.png", { frameWidth: 32, frameHeight: 48 });
    for (const name of ["tiles", "desk", "desk_principal", "bookshelf", "blackboard"]) {
      this.load.image(name, `assets/${name}.png`);
    }
  }

  create(): void {
    this.createAnimations();
    this.drawRoom();
    this.agents.forEach((a, i) => {
      const home = deskFor(a.id, i);
      this.drawDesk(a.id, home);
      this.sprites.set(a.id, new RaccoonSprite(this, a.id, home, a.name, a.model));
    });
    this.stamps = this.add.group();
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
    this.sprites.forEach((s) => s.resetAll());
    this.stamps.clear(true, true);
    this.setLockerOpen(false);
    this.seen.clear();
    this.board = initialBoard();
    this.renderBoard();
  }

  // ---- StageContext ------------------------------------------------------------

  deskOf(agentId: string | null): Point | null {
    return (agentId && this.sprites.get(agentId)?.home) || null;
  }

  stamp(at: Point, pass: boolean): void {
    const mark = this.add
      .sprite(at.x + 34, at.y - 16, "fx", sprites.fx.indexOf(pass ? "stampPass" : "stampReject"))
      .setDepth(DEPTH.fx)
      .setAngle(-12)
      .setScale(SCALE * 2)
      .setAlpha(0);
    this.stamps.add(mark);
    this.tweens.add({ targets: mark, scale: SCALE, alpha: 1, duration: 160 / this.speed, ease: "Back.easeOut" });
    this.tweens.add({
      targets: mark, alpha: 0, delay: 2800 / this.speed, duration: 500 / this.speed,
      onComplete: () => mark.destroy(),
    });
  }

  setLockerOpen(open: boolean): void {
    this.locker?.setFrame(open ? 1 : 0);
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

  private createAnimations(): void {
    for (const agent of sprites.agents) {
      for (const [name, anim] of Object.entries(sprites.anims)) {
        this.anims.create({
          key: `${agent}:${name}`,
          frames: this.anims.generateFrameNumbers("raccoons", { frames: anim.frames.map((f) => frameIndex(agent, f)) }),
          frameRate: anim.frameRate,
          repeat: anim.repeat,
        });
      }
    }
    this.anims.create({
      key: "zzz",
      frames: this.anims.generateFrameNumbers("fx", { frames: [sprites.fx.indexOf("zzz1"), sprites.fx.indexOf("zzz2")] }),
      frameRate: 2,
      repeat: -1,
    });
  }

  private renderBoard(): void {
    this.boardText?.setText(boardLines(this.board));
  }

  private drawRoom(): void {
    const map = this.make.tilemap({ data: buildFloor(), tileWidth: sprites.tileSize, tileHeight: sprites.tileSize });
    const tiles = map.addTilesetImage("tiles");
    if (tiles) map.createLayer(0, tiles, 0, 0)?.setScale(SCALE).setDepth(-1000);

    const bb = FURNITURE.blackboard;
    this.add.image(bb.x, bb.y, "blackboard").setOrigin(0.5, 0).setScale(SCALE).setDepth(-500);
    this.boardText = this.add
      .text(bb.x - 160, bb.y + 16, "", { fontFamily: FONT, fontSize: "12px", color: "#e8f5e9", lineSpacing: 8 })
      .setDepth(-499);

    FURNITURE.bookshelves.forEach((p) => this.add.image(p.x, p.y, "bookshelf").setOrigin(0.5, 1).setScale(SCALE).setDepth(p.y));
    FURNITURE.lockers.forEach((p, i) => {
      const locker = this.add.sprite(p.x, p.y, "locker", 0).setOrigin(0.5, 1).setScale(SCALE).setDepth(p.y);
      if (i === 0) this.locker = locker;
    });
    for (const label of LABELS) {
      this.add
        .text(label.x, label.y, label.text, { fontFamily: FONT, fontSize: "12px", color: "#fbfaf5", backgroundColor: "#2a2135aa", padding: { x: 3, y: 1 } })
        .setDepth(DEPTH.tags - 1);
    }
  }

  private drawDesk(agentId: string, home: Point): void {
    const key = agentId === "principal" ? "desk_principal" : "desk";
    const bottom = home.y + DESK_DROP;
    this.add.image(home.x, bottom, key).setOrigin(0.5, 1).setScale(SCALE).setDepth(bottom);
  }
}
