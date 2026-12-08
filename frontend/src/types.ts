// Mirrors backend/app/events.py and the /runs responses.

export type Action =
  | "idle" | "thinking" | "searching" | "writing"
  | "handoff" | "review_pass" | "review_reject"
  | "waiting_human" | "error" | "done";

export interface AcademyEvent {
  id: string;
  ts: string;
  run_id: string;
  agent: string; // agent_id or "system"
  action: Action;
  target: string | null;
  summary: string;
  tokens: number | null;
  cost_usd: number | null;
}

export interface AgentInfo {
  id: string;
  name: string;
  model: string;
}

export interface Issue {
  type: string;
  location: string;
  comment: string;
}

export interface Review {
  verdict: "pass" | "reject";
  score: number;
  issues: Issue[];
  fix_instructions: string;
}

export interface PendingReview {
  interrupt_id: string;
  posting_index: number;
  author: string;
  draft: { company?: string; position?: string; [key: string]: unknown };
  review: Review | null;
  retry_count: number;
}

export type RunStatus = "running" | "waiting_human" | "done" | "partial" | "failed";

export interface RunRow {
  id: string;
  created_at: string;
  request: string;
  status: RunStatus;
  cost_usd: number;
}

export interface RunSummary extends RunRow {
  postings: number;
  approved: { posting_index: number; agent: string; approved_by: string; note_path: string }[];
  failures: { posting_index: number; agent: string; reason: string }[];
  pending: PendingReview[];
}

export type WsMessage =
  | { type: "event"; event: AcademyEvent }
  | { type: "run"; run: RunSummary };

export type Decision =
  | { action: "approve" | "abort" }
  | { action: "edit"; draft: unknown };
