import type {
  AgentEvent,
  AnalyticsSummary,
  ChatMsg,
  Comment,
  KBArticle,
  SimilarMatch,
  Ticket,
  TicketListItem,
} from "./types";

const BASE = "/api";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const resp = await fetch(BASE + path, {
    headers: { "Content-Type": "application/json" },
    ...init,
  });
  if (!resp.ok) {
    let detail = resp.statusText;
    try {
      const body = await resp.json();
      detail = typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail);
    } catch {
      /* keep statusText */
    }
    throw new Error(detail);
  }
  return resp.json();
}

export const api = {
  health: () => request<{ status: string; ai_configured: boolean }>("/health"),

  listTickets: (params: Record<string, string>) =>
    request<TicketListItem[]>("/tickets?" + new URLSearchParams(params)),
  getTicket: (id: number) => request<Ticket>(`/tickets/${id}`),
  createTicket: (data: object) =>
    request<Ticket>("/tickets", { method: "POST", body: JSON.stringify(data) }),
  updateTicket: (id: number, data: object) =>
    request<Ticket>(`/tickets/${id}`, { method: "PATCH", body: JSON.stringify(data) }),
  resolveTicket: (id: number, resolution_note: string) =>
    request<Ticket>(`/tickets/${id}/resolve`, { method: "POST", body: JSON.stringify({ resolution_note }) }),
  reanalyze: (id: number) => request<{ status: string }>(`/tickets/${id}/reanalyze`, { method: "POST" }),
  similar: (id: number) =>
    request<{ available: boolean; matches: SimilarMatch[] }>(`/tickets/${id}/similar`),
  listEvents: (id: number) => request<AgentEvent[]>(`/tickets/${id}/events`),
  listComments: (id: number) => request<Comment[]>(`/tickets/${id}/comments`),
  addComment: (id: number, body: string) =>
    request<Comment>(`/tickets/${id}/comments`, { method: "POST", body: JSON.stringify({ body }) }),
  chat: (id: number, messages: ChatMsg[]) =>
    request<{ reply: string; actions: string[] }>(`/tickets/${id}/chat`, {
      method: "POST",
      body: JSON.stringify({ messages }),
    }),

  getKB: (id: number) => request<KBArticle>(`/kb/${id}`),
  listKB: (category?: string) =>
    request<KBArticle[]>("/kb" + (category ? `?category=${encodeURIComponent(category)}` : "")),
  searchKB: (q: string) =>
    request<{ mode: string; results: { article: KBArticle; similarity: number | null }[] }>(
      `/kb/search?q=${encodeURIComponent(q)}`,
    ),

  analytics: () => request<AnalyticsSummary>("/analytics/summary"),
};

export function eventStream(ticketId: number, onEvent: (e: AgentEvent) => void, onDone: () => void) {
  const source = new EventSource(`${BASE}/tickets/${ticketId}/events/stream`);
  source.onmessage = (msg) => {
    const data = JSON.parse(msg.data);
    if (data.kind === "eof") {
      source.close();
      onDone();
      return;
    }
    onEvent(data as AgentEvent);
  };
  source.onerror = () => {
    source.close();
    onDone();
  };
  return () => source.close();
}
