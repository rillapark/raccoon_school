import Phaser from "phaser";
import type { Point } from "./layout";

const BODY = 36;
const FONT = '"Noto Sans KR", "Apple SD Gothic Neo", "Malgun Gothic", sans-serif';

/** Phase 2 character: colored square + name tag + model tag + speech bubble. */
export class AgentSprite extends Phaser.GameObjects.Container {
  speed = 1;
  readonly home: Point;
  private readonly square: Phaser.GameObjects.Rectangle;
  private readonly icon: Phaser.GameObjects.Text;
  private readonly paper: Phaser.GameObjects.Rectangle;
  private readonly bubble: Phaser.GameObjects.Container;
  private readonly bubbleBg: Phaser.GameObjects.Graphics;
  private readonly bubbleText: Phaser.GameObjects.Text;

  constructor(scene: Phaser.Scene, home: Point, color: number, name: string, model: string) {
    super(scene, home.x, home.y);
    this.home = { ...home };

    this.square = scene.add.rectangle(0, 0, BODY, BODY, color).setStrokeStyle(2, 0xffffff, 0.8);
    const nameText = scene.add
      .text(0, BODY / 2 + 4, name, { fontFamily: FONT, fontSize: "13px", color: "#ffffff", fontStyle: "bold" })
      .setOrigin(0.5, 0);
    const modelText = scene.add
      .text(0, BODY / 2 + 21, model, { fontFamily: FONT, fontSize: "10px", color: "#c4c0d8", backgroundColor: "#00000066", padding: { x: 3, y: 1 } })
      .setOrigin(0.5, 0);
    this.icon = scene.add
      .text(BODY / 2 + 2, -BODY / 2 - 6, "", { fontFamily: FONT, fontSize: "15px", color: "#ffffff" })
      .setOrigin(0, 0.5);
    this.paper = scene.add.rectangle(BODY / 2 - 4, 4, 14, 18, 0xffffff).setStrokeStyle(1, 0x888888).setVisible(false);

    this.bubbleBg = scene.add.graphics();
    this.bubbleText = scene.add
      .text(0, 0, "", { fontFamily: FONT, fontSize: "12px", color: "#1e1b2e", wordWrap: { width: 150, useAdvancedWrap: true }, align: "center" })
      .setOrigin(0.5, 1);
    this.bubble = scene.add.container(0, -BODY / 2 - 12, [this.bubbleBg, this.bubbleText]).setVisible(false);

    this.add([this.square, nameText, modelText, this.paper, this.icon, this.bubble]);
    scene.add.existing(this);
  }

  /** Clear per-action decorations before the next action plays. */
  clearTransient(): void {
    this.bubble.setVisible(false);
    this.icon.setText("");
    this.paper.setVisible(false);
    this.square.setStrokeStyle(2, 0xffffff, 0.8);
  }

  resetAll(): void {
    this.scene.tweens.killTweensOf(this);
    this.clearTransient();
    this.setPosition(this.home.x, this.home.y);
    this.setDepth(0);
  }

  say(text: string): void {
    this.bubbleText.setText(text);
    const pad = 6;
    const w = Math.max(this.bubbleText.width + pad * 2, 28);
    const h = this.bubbleText.height + pad * 2;
    this.bubbleText.setPosition(0, -pad);
    this.bubbleBg.clear();
    this.bubbleBg.fillStyle(0xffffff, 0.95);
    this.bubbleBg.fillRoundedRect(-w / 2, -h, w, h, 6);
    this.bubbleBg.fillTriangle(-5, 0, 5, 0, 0, 7);
    this.bubble.setVisible(true);
  }

  setIcon(text: string): void {
    this.icon.setText(text);
  }

  setAlert(on: boolean): void {
    this.square.setStrokeStyle(on ? 4 : 2, on ? 0xff3b3b : 0xffffff, on ? 1 : 0.8);
  }

  carryPaper(on: boolean): void {
    this.paper.setVisible(on);
  }

  isHome(): boolean {
    return Math.hypot(this.x - this.home.x, this.y - this.home.y) < 1;
  }

  walkTo(p: Point): Promise<void> {
    const distance = Math.hypot(p.x - this.x, p.y - this.y);
    if (distance < 1) return Promise.resolve();
    this.setDepth(10); // walk in front of furniture
    return this.tween({ x: p.x, y: p.y, duration: (distance / 0.35) / this.speed, ease: "Sine.easeInOut" });
  }

  async goHome(): Promise<void> {
    await this.walkTo(this.home);
    this.setDepth(0);
  }

  /** Typing: quick small hops. */
  typing(): Promise<void> {
    return this.tween({ y: this.y - 3, duration: 90 / this.speed, yoyo: true, repeat: 4 });
  }

  /** Rummaging or stamping: side-to-side shake. */
  shake(): Promise<void> {
    return this.tween({ x: this.x + 4, duration: 60 / this.speed, yoyo: true, repeat: 5 });
  }

  private tween(config: Omit<Phaser.Types.Tweens.TweenBuilderConfig, "targets">): Promise<void> {
    return new Promise((resolve) => {
      this.scene.tweens.add({ ...config, targets: this, onComplete: () => resolve(), onStop: () => resolve() });
    });
  }
}
