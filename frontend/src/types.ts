export interface TicketListItem {
  id: number;
  created_at: string;
  summary: string;
  status: string;
  priority: string | null;
  category: string | null;
  channel: string;
  source: string;
  analysis_status: string;
}

export interface Analysis {
  category: string;
  priority: string;
  confidence: number;
  reasoning: string;
  probable_root_cause: string;
  fix_steps: string[];
  kb_citations: number[];
  duplicate_ticket_ids: number[];
  needs_human: boolean;
  moves_used: number;
  fallback?: boolean;
}

export interface Ticket extends TicketListItem {
  description: string;
  requester_department: string | null;
  affected_service: string | null;
  assigned_agent: string | null;
  escalated: boolean;
  resolution_note: string | null;
  resolved_at: string | null;
  analysis: Analysis | null;
}

export interface KBArticle {
  id: number;
  created_at: string;
  title: string;
  symptom: string;
  root_cause: string;
  fix_steps: string[];
  category: string | null;
  source_ticket_ids: number[];
  created_from: string;
}

export interface AgentEvent {
  kind: string;
  payload: { text?: string; tool?: string; summary?: string; final?: boolean };
  created_at: string;
}

export interface SimilarMatch {
  ticket_id: number;
  summary: string;
  category: string | null;
  priority: string | null;
  similarity: number;
}

export interface Comment {
  id: number;
  created_at: string;
  author: string;
  body: string;
}

export interface ChatMsg {
  role: "user" | "assistant";
  content: string;
}

export interface AnalyticsSummary {
  by_status: Record<string, number>;
  by_category: Record<string, number>;
  by_priority: Record<string, number>;
  monthly_volume: { month: string; count: number }[];
  sla_breach_by_priority: Record<string, { total: number; breached: number; rate: number }>;
}

export const CATEGORIES = [
  "Access Management",
  "Laptop / Endpoint",
  "Network & VPN",
  "Email & Collaboration",
  "ERP / WMS",
  "Printers & Devices",
  "Security",
  "Telephony",
];
