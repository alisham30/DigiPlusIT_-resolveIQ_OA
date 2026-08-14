import { useCallback, useEffect, useState } from "react";
import { api } from "../api";
import { CATEGORIES, type AnalyticsSummary, type TicketListItem } from "../types";
import { NewTicketForm } from "./NewTicketForm";
import { PriorityBadge, StatusBadge } from "./badges";

export function TicketBoard({ onOpen }: { onOpen: (id: number) => void }) {
  const [summary, setSummary] = useState<AnalyticsSummary | null>(null);
  useEffect(() => {
    api.analytics().then(setSummary).catch(() => {});
  }, []);
  const [tickets, setTickets] = useState<TicketListItem[]>([]);
  const [status, setStatus] = useState("");
  const [category, setCategory] = useState("");
  const [priority, setPriority] = useState("");
  const [q, setQ] = useState("");
  const [showForm, setShowForm] = useState(false);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  const load = useCallback(() => {
    const params: Record<string, string> = {};
    if (status) params.status = status;
    if (category) params.category = category;
    if (priority) params.priority = priority;
    if (q.trim()) params.q = q.trim();
    api
      .listTickets(params)
      .then((t) => {
        setTickets(t);
        setError("");
      })
      .catch((e) => setError("Could not load tickets: " + e.message))
      .finally(() => setLoading(false));
  }, [status, category, priority, q]);

  useEffect(() => {
    const timer = setTimeout(load, q ? 300 : 0);
    return () => clearTimeout(timer);
  }, [load, q]);

  return (
    <div>
      {summary && (
        <div className="tiles">
          <div className="tile">
            <div className="k">Open queue</div>
            <div className="v">{summary.by_status.open ?? 0}</div>
            <div className="s">{summary.by_status.in_progress ?? 0} in progress</div>
          </div>
          <div className="tile">
            <div className="k">P1 critical</div>
            <div className={"v" + ((summary.by_priority.P1 ?? 0) > 0 ? " crit" : "")}>{summary.by_priority.P1 ?? 0}</div>
            <div className="s">across all statuses</div>
          </div>
          <div className="tile">
            <div className="k">Resolved all-time</div>
            <div className="v">{(summary.by_status.resolved ?? 0) + (summary.by_status.closed ?? 0)}</div>
            <div className="s">feeding the knowledge base</div>
          </div>
          <div className="tile ai-tile">
            <div className="k">Total tickets</div>
            <div className="v">{Object.values(summary.by_status).reduce((a, b) => a + b, 0)}</div>
            <div className="s">every new one agent-analyzed</div>
          </div>
        </div>
      )}
      <div className="toolbar">
        <h1 style={{ fontSize: 20, marginRight: "auto" }}>Tickets</h1>
        <input type="search" placeholder="Search summary or description" value={q}
               onChange={(e) => setQ(e.target.value)} />
        <select value={status} onChange={(e) => setStatus(e.target.value)}>
          <option value="">All statuses</option>
          <option value="open">Open</option>
          <option value="in_progress">In progress</option>
          <option value="resolved">Resolved</option>
          <option value="closed">Closed</option>
        </select>
        <select value={category} onChange={(e) => setCategory(e.target.value)}>
          <option value="">All categories</option>
          {CATEGORIES.map((c) => (
            <option key={c}>{c}</option>
          ))}
        </select>
        <select value={priority} onChange={(e) => setPriority(e.target.value)}>
          <option value="">All priorities</option>
          {["P1", "P2", "P3", "P4"].map((p) => (
            <option key={p}>{p}</option>
          ))}
        </select>
        <button className="btn primary" onClick={() => setShowForm(true)}>
          New ticket
        </button>
      </div>

      {error && <div className="warn-box">{error}</div>}

      <div className="card" style={{ padding: 0, overflowX: "auto" }}>
        <table className="ticket-table">
          <thead>
            <tr>
              <th>ID</th>
              <th>Summary</th>
              <th>Category</th>
              <th>Priority</th>
              <th>Status</th>
              <th>AI</th>
              <th>Created</th>
            </tr>
          </thead>
          <tbody>
            {tickets.map((t) => (
              <tr key={t.id} onClick={() => onOpen(t.id)}>
                <td className="muted">#{t.id}</td>
                <td className="summary-cell">{t.summary}</td>
                <td>{t.category ?? <span className="muted">-</span>}</td>
                <td><PriorityBadge priority={t.priority} /></td>
                <td><StatusBadge status={t.status} /></td>
                <td className="muted" style={{ fontSize: 12 }}>{aiLabel(t.analysis_status)}</td>
                <td className="muted" style={{ fontSize: 12 }}>{new Date(t.created_at).toLocaleDateString()}</td>
              </tr>
            ))}
          </tbody>
        </table>
        {loading && <div className="empty">Loading tickets...</div>}
        {!loading && tickets.length === 0 && <div className="empty">No tickets match these filters.</div>}
      </div>

      {showForm && (
        <NewTicketForm
          onClose={() => setShowForm(false)}
          onCreated={(id) => {
            setShowForm(false);
            onOpen(id);
          }}
        />
      )}
    </div>
  );
}

function aiLabel(status: string): string {
  switch (status) {
    case "done": return "analyzed";
    case "fallback": return "basic";
    case "running": return "analyzing...";
    case "pending": return "queued";
    case "failed": return "failed";
    default: return "-";
  }
}
