export type Sleep = (ms: number) => Promise<void>;

export const realSleep: Sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

/** When this many items are waiting, play at double speed to catch up. */
export const CATCH_UP_BACKLOG = 4;

/**
 * Plays items one after another. Each item lasts at least `minMs / speed`,
 * even if its animation finishes sooner, so speech bubbles stay readable.
 * A long backlog plays at 2x so the screen does not fall far behind.
 */
export class ActionQueue<T> {
  speed = 1;
  private items: T[] = [];
  private running = false;
  private generation = 0;
  private idleWaiters: (() => void)[] = [];

  constructor(
    private readonly play: (item: T, speed: number) => Promise<void>,
    private readonly minMs = 1200,
    private readonly sleep: Sleep = realSleep,
  ) {}

  get size(): number {
    return this.items.length + (this.running ? 1 : 0);
  }

  push(item: T): void {
    this.items.push(item);
    if (!this.running) void this.drain();
  }

  /** Drop everything not yet started (used when switching runs). */
  clear(): void {
    this.items = [];
    this.generation++;
  }

  whenIdle(): Promise<void> {
    if (!this.running && this.items.length === 0) return Promise.resolve();
    return new Promise((resolve) => this.idleWaiters.push(resolve));
  }

  private async drain(): Promise<void> {
    this.running = true;
    const generation = this.generation;
    while (this.items.length > 0 && generation === this.generation) {
      const speed = this.speed * (this.items.length >= CATCH_UP_BACKLOG ? 2 : 1);
      const item = this.items.shift() as T;
      try {
        await Promise.all([this.play(item, speed), this.sleep(this.minMs / speed)]);
      } catch (err) {
        console.error("animation failed", err);
      }
    }
    this.running = false;
    if (this.items.length > 0) {
      void this.drain(); // items pushed after a clear() while the old loop was finishing
      return;
    }
    this.idleWaiters.splice(0).forEach((resolve) => resolve());
  }
}
