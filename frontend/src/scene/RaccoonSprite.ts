import Phaser from "phaser";
import sprites from "../generated/sprites.json";
import { animKey, frameIndex, type AnimName } from "./animations";
import { SCALE, type Point } from "./layout";

export const FONT = "Galmuri11, 'Noto Sans KR', sans-serif";
export const SMALL_FONT = "Galmuri9, 'Noto Sans KR', sans-serif";
const SPRITE_H = sprites.frameSize * SCALE; // 48
const WALK_PX_PER_MS = 0.3;

/** Depth bands: everything in the room is y-sorted below these. */
export const DEPTH = { tags: 5000, fx: 6000, bubble: 7000 };

/**
 * Pixel raccoon with name/model tags, a speech bubble and a floating effect.
 * Parts live at different depths (tags stay readable in front of desks), so
 * this is a plain class that keeps them in sync rather than a Container.
 */
export class RaccoonSprite {
  speed = 1;
  readonly home: Point;
  private readonly body: Phaser.GameObjects.Sprite;
  private readonly tags: Phaser.GameObjects.Container;
  private readonly bubble: Phaser.GameObjects.Container;
  private readonly bubbleBg: Phaser.GameObjects.Graphics;
  private readonly bubbleText: Phaser.GameObjects.Text;
  private readonly fx: Phaser.GameObjects.Sprite;
  private walking: Phaser.Tweens.Tween | null = null;

  constructor(
    private readonly scene: Phaser.Scene,
    private readonly agentId: string,
    home: Point,
    name: string,
    model: string,
  ) {
    this.home = { ...home };
    this.body = scene.add
      .sprite(home.x, home.y, "raccoons", frameIndex(agentId, "stand"))
      .setOrigin(0.5, 1)
      .setScale(SCALE);

    const nameText = scene.add
      .text(0, 0, name, { fontFamily: FONT, fontSize: "12px", color: "#ffffff", backgroundColor: "#2a2135cc", padding: { x: 3, y: 1 } })
      .setOrigin(0.5, 0);
    const modelText = scene.add
      .text(0, 17, model, { fontFamily: SMALL_FONT, fontSize: "10px", color: "#d8d4ec", backgroundColor: "#2a2135aa", padding: { x: 3, y: 1 } })
      .setOrigin(0.5, 0);
    this.tags = scene.add.container(0, 0, [nameText, modelText]).setDepth(DEPTH.tags);

    this.bubbleBg = scene.add.graphics();
    this.bubbleText = scene.add
      .text(0, 0, "", { fontFamily: FONT, fontSize: "12px", color: "#2a2135", wordWrap: { width: 150, useAdvancedWrap: true }, align: "center" })
      .setOrigin(0.5, 1);
    this.bubble = scene.add.container(0, 0, [this.bubbleBg, this.bubbleText]).setDepth(DEPTH.bubble).setVisible(false);

    this.fx = scene.add.sprite(0, 0, "fx", 0).setScale(SCALE).setDepth(DEPTH.fx).setVisible(false);
    this.place(home.x, home.y);
  }

  get x(): number {
    return this.body.x;
  }

  get y(): number {
    return this.body.y;
  }

  isHome(): boolean {
    return Math.hypot(this.x - this.home.x, this.y - this.home.y) < 1;
  }

  // ---- poses -----------------------------------------------------------------

  /** Back to the plain standing frame. */
  rest(): void {
    this.body.stop();
    this.body.setFrame(frameIndex(this.agentId, "stand"));
  }

  /** Start a looping animation; it keeps going until the next action. */
  loop(anim: AnimName): void {
    this.body.anims.timeScale = this.speed;
    this.body.play(animKey(this.agentId, anim), true);
  }

  /** Play a finite animation and wait for it to finish. */
  once(anim: AnimName): Promise<void> {
    return new Promise((resolve) => {
      this.body.anims.timeScale = this.speed;
      this.body.once(Phaser.Animations.Events.ANIMATION_COMPLETE, () => resolve());
      this.body.play(animKey(this.agentId, anim));
    });
  }

  pause(ms: number): Promise<void> {
    return new Promise((resolve) => this.scene.time.delayedCall(ms / this.speed, resolve));
  }

  // ---- decorations -----------------------------------------------------------

  say(text: string): void {
    this.bubbleText.setText(text);
    const pad = 5;
    const w = Math.max(Math.ceil(this.bubbleText.width) + pad * 2, 24);
    const h = Math.ceil(this.bubbleText.height) + pad * 2;
    this.bubbleText.setPosition(0, -pad - 6);
    const g = this.bubbleBg.clear();
    g.fillStyle(0x2a2135).fillRect(-w / 2 - 2, -h - 8, w + 4, h + 4); // pixel border
    g.fillStyle(0xfbfaf5).fillRect(-w / 2, -h - 6, w, h);
    g.fillStyle(0x2a2135).fillRect(-4, -6, 8, 2).fillRect(-2, -4, 4, 2);
    g.fillStyle(0xfbfaf5).fillRect(-2, -6, 4, 2);
    this.bubble.setVisible(true);
  }

  showFx(anim: string): void {
    this.fx.setVisible(true).play(anim, true);
  }

  /** Hide the bubble and effects and stand still, before the next action. */
  clearTransient(): void {
    this.bubble.setVisible(false);
    this.fx.stop();
    this.fx.setVisible(false);
    this.rest();
  }

  resetAll(): void {
    this.walking?.stop();
    this.walking = null;
    this.clearTransient();
    this.body.setFlipX(false);
    this.place(this.home.x, this.home.y);
  }

  // ---- movement --------------------------------------------------------------

  walkTo(p: Point, carry = false): Promise<void> {
    const distance = Math.hypot(p.x - this.x, p.y - this.y);
    if (distance < 1) return Promise.resolve();
    this.body.setFlipX(p.x < this.x);
    this.loop(carry ? "carry" : "walk");
    const pos = { x: this.x, y: this.y };
    return new Promise((resolve) => {
      this.walking = this.scene.tweens.add({
        targets: pos,
        x: p.x,
        y: p.y,
        duration: distance / WALK_PX_PER_MS / this.speed,
        onUpdate: () => this.place(pos.x, pos.y),
        onComplete: () => {
          this.walking = null;
          this.body.setFlipX(false);
          this.rest();
          resolve();
        },
        onStop: () => resolve(),
      });
    });
  }

  goHome(): Promise<void> {
    return this.walkTo(this.home);
  }

  /** Move every part together; depth follows the feet (y-sorting). */
  private place(x: number, y: number): void {
    const rx = Math.round(x);
    const ry = Math.round(y);
    this.body.setPosition(rx, ry).setDepth(ry);
    this.tags.setPosition(rx, ry + 4);
    this.bubble.setPosition(rx, ry - SPRITE_H - 2);
    this.fx.setPosition(rx + 22, ry - SPRITE_H - 8);
  }
}
