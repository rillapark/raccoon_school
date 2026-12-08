import { describe, expect, it } from "vitest";
import { applyEvent, boardLines, initialBoard } from "./board";
import { splitPostings } from "./api";
import type { AcademyEvent } from "./types";

const names = { job_analyst: "공고분석관", reviewer: "검수관", system: "시스템" };
let n = 0;
const ev = (agent: string, action: AcademyEvent["action"], extra: Partial<AcademyEvent> = {}): AcademyEvent => ({
  id: String(n++), ts: "2026-12-08T00:00:00Z", run_id: "r", agent, action,
  target: null, summary: "요약", tokens: null, cost_usd: null, ...extra,
});

describe("board", () => {
  it("derives stage, cost, rejections and saved notes from events only", () => {
    const events = [
      ev("job_analyst", "thinking"),
      ev("job_analyst", "writing", { cost_usd: 0.01 }),
      ev("job_analyst", "handoff", { target: "reviewer" }),
      ev("reviewer", "review_reject", { target: "job_analyst", cost_usd: 0.002 }),
      ev("job_analyst", "writing", { cost_usd: 0.01 }),
      ev("reviewer", "review_pass", { target: "job_analyst", cost_usd: 0.002 }),
      ev("job_analyst", "done"),
      ev("system", "done", { summary: "실행 종료: 노트 1/1개 저장" }),
    ];
    const state = events.slice(0, 3).reduce((s, e) => applyEvent(s, e, names), initialBoard());
    expect(state.stage).toBe("공고분석관 → 검수관: 전달 중");

    const final = events.reduce((s, e) => applyEvent(s, e, names), initialBoard());
    expect(final.costUsd).toBeCloseTo(0.024);
    expect(final.rejections).toBe(1);
    expect(final.saved).toBe(1);
    expect(final.stage).toBe("실행 종료: 노트 1/1개 저장");
    expect(boardLines(final)[1]).toBe("누적 비용: $0.0240");
  });

  it("does not count a human discard as a reviewer rejection", () => {
    const s = applyEvent(initialBoard(), ev("system", "review_reject", { target: "job_analyst" }), names);
    expect(s.rejections).toBe(0);
  });
});

describe("splitPostings", () => {
  it("splits on lines with only ---", () => {
    expect(splitPostings("공고 A\n---\n공고 B\n  ---  \n\n")).toEqual(["공고 A", "공고 B"]);
  });
});
