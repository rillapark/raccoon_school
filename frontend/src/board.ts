import type { AcademyEvent, Action } from "./types";

/** Blackboard: stage, total cost and rejection count, derived from events only. */
export interface BoardState {
  stage: string;
  costUsd: number;
  rejections: number;
  saved: number;
}

export const initialBoard = (): BoardState => ({ stage: "대기 중", costUsd: 0, rejections: 0, saved: 0 });

const LABELS: Record<Action, string> = {
  idle: "쉬는 중",
  thinking: "생각 중",
  searching: "자료 찾는 중",
  writing: "작성 중",
  handoff: "전달 중",
  review_pass: "검수 통과",
  review_reject: "반려",
  waiting_human: "사람 확인 대기",
  error: "오류",
  done: "완료",
};

export function stageText(e: AcademyEvent, names: Record<string, string>): string {
  const who = names[e.agent] ?? e.agent;
  if (e.agent === "system" && e.action === "done") return e.summary;
  const to = e.target ? ` → ${names[e.target] ?? e.target}` : "";
  return `${who}${to}: ${LABELS[e.action]}`;
}

export function applyEvent(
  state: BoardState,
  e: AcademyEvent,
  names: Record<string, string>,
): BoardState {
  return {
    stage: stageText(e, names),
    costUsd: state.costUsd + (e.cost_usd ?? 0),
    rejections: state.rejections + (e.action === "review_reject" && e.agent !== "system" ? 1 : 0),
    saved: state.saved + (e.action === "done" && e.agent !== "system" ? 1 : 0),
  };
}

export function boardLines(state: BoardState): string[] {
  return [
    `진행: ${state.stage}`,
    `누적 비용: $${state.costUsd.toFixed(4)}`,
    `반려: ${state.rejections}회   저장된 노트: ${state.saved}개`,
  ];
}
