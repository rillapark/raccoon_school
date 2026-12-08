import { api, ApiError, splitPostings } from "../api";
import type { Decision, PendingReview, RunRow, RunSummary } from "../types";

const $ = <T extends HTMLElement>(id: string) => document.getElementById(id) as T;

const STATUS_KO: Record<string, string> = {
  running: "진행 중",
  waiting_human: "사람 확인 대기",
  done: "완료",
  partial: "일부 완료",
  failed: "실패",
};

export interface PanelHandlers {
  onStart(request: string, postings: string[]): Promise<void>;
  onReplay(runId: string): Promise<void>;
  onSpeed(speed: number): void;
}

function el<K extends keyof HTMLElementTagNameMap>(
  tag: K,
  props: Record<string, unknown> = {},
  children: (Node | string)[] = [],
): HTMLElementTagNameMap[K] {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...children);
  return node;
}

function errorText(err: unknown): string {
  return err instanceof ApiError ? `(${err.status}) ${err.message}` : String(err);
}

export class Panel {
  constructor(private readonly handlers: PanelHandlers) {
    $<HTMLButtonElement>("start").onclick = () => void this.start();
    $<HTMLButtonElement>("refresh").onclick = () => void this.refreshRuns();
    $<HTMLSelectElement>("speed").onchange = () => handlers.onSpeed(this.speed);
  }

  get speed(): number {
    return Number($<HTMLSelectElement>("speed").value);
  }

  showMock(mock: boolean): void {
    $("mock-badge").hidden = !mock;
  }

  setConnection(text: string): void {
    $("connection").textContent = text;
  }

  showRun(run: RunSummary, mode: "live" | "replay"): void {
    const info = $("run-info");
    info.replaceChildren(
      el("div", {}, [mode === "replay" ? "▶ 다시보기 " : "● 실시간 ", el("code", { textContent: run.id })]),
      el("div", {}, ["상태 ", el("span", { className: `status ${run.status}`, textContent: STATUS_KO[run.status] ?? run.status })]),
      el("div", { textContent: `공고 ${run.postings}개 · 저장 ${run.approved.length}개 · 비용 $${run.cost_usd.toFixed(4)}` }),
      ...run.approved.map((a) => el("div", { textContent: `📄 ${a.note_path.split("/").slice(-2).join("/")}` })),
      ...run.failures.map((f) => el("div", { className: "error", textContent: `⚠️ 공고 ${f.posting_index + 1}: ${f.reason.slice(0, 120)}` })),
    );
    this.showPending(mode === "live" ? run.id : null, run.pending);
  }

  async refreshRuns(): Promise<void> {
    const runs = await api.listRuns();
    $("runs").replaceChildren(...runs.map((r) => this.runItem(r)));
  }

  private runItem(run: RunRow): HTMLLIElement {
    const button = el("button", { className: "small", textContent: "다시보기" });
    button.onclick = () => void this.handlers.onReplay(run.id);
    return el("li", {}, [
      el("span", { title: run.request, textContent: `${run.id} · ${STATUS_KO[run.status] ?? run.status}` }),
      button,
    ]);
  }

  private async start(): Promise<void> {
    const button = $<HTMLButtonElement>("start");
    const error = $("start-error");
    const postings = splitPostings($<HTMLTextAreaElement>("postings").value);
    error.textContent = "";
    if (postings.length === 0) {
      error.textContent = "채용공고를 붙여넣어 주세요.";
      return;
    }
    button.disabled = true;
    try {
      await this.handlers.onStart($<HTMLInputElement>("request").value, postings);
    } catch (err) {
      error.textContent = errorText(err);
    } finally {
      button.disabled = false;
    }
  }

  private showPending(runId: string | null, pending: PendingReview[]): void {
    const section = $("human");
    section.hidden = !runId || pending.length === 0;
    if (!runId) return;
    $("human-list").replaceChildren(...pending.map((p) => this.pendingCard(runId, p)));
  }

  private pendingCard(runId: string, p: PendingReview): HTMLElement {
    const error = el("p", { className: "error" });
    const editor = el("textarea", { rows: 10, value: JSON.stringify(p.draft, null, 2) });
    const buttons: HTMLButtonElement[] = [];

    const decide = async (decision: Decision) => {
      buttons.forEach((b) => (b.disabled = true));
      error.textContent = "";
      try {
        await api.approve(runId, p.interrupt_id, decision);
        card.replaceChildren(el("div", { textContent: "전달했습니다. 그래프가 다시 진행됩니다." }));
      } catch (err) {
        error.textContent = errorText(err);
        buttons.forEach((b) => (b.disabled = false));
      }
    };
    const button = (text: string, className: string, decision: () => Decision | null) => {
      const b = el("button", { className, textContent: text });
      b.onclick = () => {
        const d = decision();
        if (d) void decide(d);
      };
      buttons.push(b);
      return b;
    };
    const parseEdit = (): Decision | null => {
      try {
        return { action: "edit", draft: JSON.parse(editor.value) };
      } catch {
        error.textContent = "JSON 형식이 올바르지 않습니다.";
        return null;
      }
    };

    const review = p.review;
    const card = el("div", { className: "card" }, [
      el("strong", { textContent: `공고 ${p.posting_index + 1}: ${p.draft.company ?? "?"} — ${p.draft.position ?? "?"}` }),
      el("div", { textContent: `재작성 ${p.retry_count}회 후에도 반려됨${review ? ` (마지막 ${review.score}점)` : ""}` }),
      el("ul", {}, (review?.issues ?? []).map((i) => el("li", { textContent: `[${i.type}] ${i.location}: ${i.comment}` }))),
      review?.fix_instructions ? el("div", { textContent: `수정 지시: ${review.fix_instructions}` }) : "",
      el("div", { className: "actions" }, [
        button("그대로 승인", "ok", () => ({ action: "approve" })),
        button("폐기", "danger", () => ({ action: "abort" })),
      ]),
      el("details", {}, [el("summary", { textContent: "직접 고쳐서 승인" }), editor, button("수정본으로 승인", "ok", parseEdit)]),
      error,
    ]);
    return card;
  }
}
