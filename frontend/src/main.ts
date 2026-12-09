import Phaser from "phaser";
import "galmuri/dist/galmuri.css";
import "./style.css";
import { api, streamRun, type ConnectionState } from "./api";
import { realSleep } from "./queue";
import { ClassroomScene } from "./scene/ClassroomScene";
import { HEIGHT, WIDTH } from "./scene/layout";
import type { RunStatus } from "./types";
import { Panel } from "./ui/panel";

const ACTIVE: RunStatus[] = ["running", "waiting_human"];
const MAX_REPLAY_GAP_MS = 3000;
const CONNECTION_KO: Record<ConnectionState, string> = {
  connecting: "연결 중…",
  open: "🟢 실시간 연결됨",
  closed: "⚪ 연결 끊김 (재연결 시도)",
};

class Controller {
  private stopStream: (() => void) | null = null;
  private session = 0; // bumps whenever the screen switches runs

  constructor(private readonly scene: ClassroomScene, private readonly panel: Panel) {}

  private switchRun(): number {
    this.stopStream?.();
    this.stopStream = null;
    this.panel.setConnection("");
    this.scene.reset();
    return ++this.session;
  }

  watchLive(runId: string): void {
    this.switchRun();
    this.scene.setSpeed(1);
    this.stopStream = streamRun(
      runId,
      (msg) => {
        if (msg.type === "event") {
          this.scene.handle(msg.event);
        } else {
          this.panel.showRun(msg.run, "live");
          void this.panel.refreshRuns();
        }
      },
      (state) => this.panel.setConnection(CONNECTION_KO[state]),
    );
  }

  async start(request: string, postings: string[]): Promise<void> {
    const { run_id } = await api.startRun(request, postings);
    this.watchLive(run_id);
    await this.panel.refreshRuns();
  }

  /** Replays stored events through the same queues, keeping their original
   * spacing (capped) so characters still take turns. */
  async replay(runId: string): Promise<void> {
    const session = this.switchRun();
    const [run, events] = await Promise.all([api.getRun(runId), api.events(runId)]);
    this.panel.showRun(run, "replay");
    const speed = this.panel.speed;
    this.scene.setSpeed(speed);
    let previous = events.length ? Date.parse(events[0].ts) : 0;
    for (const event of events) {
      const gap = Math.min(Date.parse(event.ts) - previous, MAX_REPLAY_GAP_MS);
      previous = Date.parse(event.ts);
      if (gap > 0) await realSleep(gap / speed);
      if (session !== this.session) return; // user switched to another run
      this.scene.handle(event);
    }
  }
}

async function boot(): Promise<void> {
  const [{ mock, agents }] = await Promise.all([
    api.agents(),
    // Phaser draws text on canvas: the pixel fonts must be loaded first
    document.fonts.load("12px Galmuri11"),
    document.fonts.load("10px Galmuri9"),
  ]);
  const scene = new ClassroomScene();
  const game = new Phaser.Game({
    type: Phaser.AUTO,
    parent: "game",
    width: WIDTH,
    height: HEIGHT,
    backgroundColor: "#2b2640",
    pixelArt: true,
  });
  game.scene.add("classroom", scene, true, { agents });
  await scene.ready;
  if (import.meta.env.DEV) Object.assign(window, { academy: { game, scene } }); // for debugging/e2e

  let controller: Controller | null = null;
  const panel = new Panel({
    onStart: (request, postings) => controller!.start(request, postings),
    onReplay: (runId) => controller!.replay(runId),
    onSpeed: (speed) => scene.setSpeed(speed),
  });
  controller = new Controller(scene, panel);
  panel.showMock(mock);

  const runs = await api.listRuns();
  await panel.refreshRuns();
  const active = runs.find((r) => ACTIVE.includes(r.status));
  if (active) controller.watchLive(active.id); // reopen the page mid-run
}

boot().catch((err) => {
  document.getElementById("connection")!.textContent = `⚠️ 백엔드에 연결할 수 없습니다: ${err}`;
});
