import type { AcademyEvent, AgentInfo, Decision, RunRow, RunSummary, WsMessage } from "./types";

const BASE = "/api";

export class ApiError extends Error {
  constructor(readonly status: number, message: string) {
    super(message);
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(BASE + path, {
    ...init,
    headers: { "Content-Type": "application/json", ...init?.headers },
  });
  if (!res.ok) {
    let detail = await res.text();
    try {
      const body = JSON.parse(detail);
      detail = typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail);
    } catch {
      /* keep raw text */
    }
    throw new ApiError(res.status, detail);
  }
  return res.json() as Promise<T>;
}

export const api = {
  agents: () => request<{ mock: boolean; agents: AgentInfo[] }>("/agents"),
  listRuns: () => request<RunRow[]>("/runs"),
  getRun: (id: string) => request<RunSummary>(`/runs/${id}`),
  events: (id: string) => request<AcademyEvent[]>(`/runs/${id}/events`),
  startRun: (req: string, postings: string[]) =>
    request<{ run_id: string }>("/runs", {
      method: "POST",
      body: JSON.stringify({ request: req, postings }),
    }),
  approve: (runId: string, interruptId: string, decision: Decision) =>
    request<{ ok: boolean }>(`/runs/${runId}/approve`, {
      method: "POST",
      body: JSON.stringify({ interrupt_id: interruptId, ...decision }),
    }),
};

export type ConnectionState = "connecting" | "open" | "closed";

/** Live event stream for one run. Reconnects until stopped; the server
 * resends history on every connect and the scene drops duplicate ids. */
export function streamRun(
  runId: string,
  onMessage: (msg: WsMessage) => void,
  onState: (state: ConnectionState) => void = () => {},
): () => void {
  let socket: WebSocket | null = null;
  let stopped = false;
  let retry: ReturnType<typeof setTimeout> | undefined;

  const connect = () => {
    onState("connecting");
    const proto = location.protocol === "https:" ? "wss" : "ws";
    socket = new WebSocket(`${proto}://${location.host}/ws/runs/${runId}`);
    socket.onopen = () => onState("open");
    socket.onmessage = (e) => onMessage(JSON.parse(e.data) as WsMessage);
    socket.onclose = (e) => {
      onState("closed");
      if (!stopped && e.code !== 4404) retry = setTimeout(connect, 1500);
    };
  };

  connect();
  return () => {
    stopped = true;
    clearTimeout(retry);
    socket?.close();
  };
}

/** Split pasted text into postings on lines that contain only `---`. */
export function splitPostings(text: string): string[] {
  return text
    .split(/^\s*---\s*$/m)
    .map((p) => p.trim())
    .filter(Boolean);
}
