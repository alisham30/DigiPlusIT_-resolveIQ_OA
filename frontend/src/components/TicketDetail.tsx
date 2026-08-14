import { useCallback, useEffect, useState } from "react";
import { api } from "../api";
import type { Comment, KBArticle, SimilarMatch, Ticket } from "../types";
import { ActivityFeed } from "./ActivityFeed";
import { AnalysisPanel } from "./AnalysisPanel";
import { Copilot } from "./Copilot";
import { PriorityBadge, StatusBadge } from "./badges";

export function TicketDetail({ id, onBack, onOpenTicket }: {
  id: number;
  onBack: () => void;
  onOpenTicket: (id: number) => void;
}) {
  const [ticket, setTicket] = useState<Ticket | null>(null);
  const [similar, setSimilar] = useState<SimilarMatch[]>([]);
  const [comments, setComments] = useState<Comment[]>([]);
  const [article, setArticle] = useState<KBArticle | null>(null);
  const [resolveOpen, setResolveOpen] = useState(false);
  const [resolutionNote, setResolutionNote] = useState("");
  const [noteInput, setNoteInput] = useState("");
  const [error, setError] = useState("");

  const refresh = useCallback(() => {
    api.getTicket(id).then(setTicket).catch((e) => setError(e.message));
    api.similar(id).then((r) => setSimilar(r.matches)).catch(() => setSimilar([]));
    api.listComments(id).then(setComments).catch(() => setComments([]));
  }, [id]);

  useEffect(refresh, [refresh]);

  if (error) return <div className="warn-box">{error}</div>;
  if (!ticket) return <div className="empty">Loading ticket...</div>;

  const analysisRunning = ticket.analysis_status === "pending" || ticket.analysis_status === "running";

  const setStatus = async (status: string) => {
    try {
      setTicket(await api.updateTicket(id, { status }));
    } catch (e) {
      setError((e as Error).message);
      setTimeout(() => setError(""), 4000);
    }
  };

  const submitResolve = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.resolveTicket(id, resolutionNote.trim());
      setResolveOpen(false);
      setResolutionNote("");
      refresh();
    } catch (err) {
      setError((err as Error).message);
      setTimeout(() => setError(""), 4000);
    }
  };

  const addNote = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!noteInput.trim()) return;
    await api.addComment(id, noteInput.trim());
    setNoteInput("");
    api.listComments(id).then(setComments);
  };

  const openCitation = (articleId: number) => {
    api.getKB(articleId).then(setArticle).catch(() => {});
  };

  return (
    <div>
      <div className="toolbar">
        <button className="btn" onClick={onBack}>Back</button>
        <h1 style={{ fontSize: 18 }}>Ticket #{ticket.id}</h1>
        <StatusBadge status={ticket.status} />
        <PriorityBadge priority={ticket.priority} />
        <div style={{ marginLeft: "auto", display: "flex", gap: 8 }}>
          {ticket.status === "open" && (
            <button className="btn" onClick={() => setStatus("in_progress")}>Start progress</button>
          )}
          {(ticket.status === "resolved" || ticket.status === "closed") && (
            <button className="btn" onClick={() => setStatus("in_progress")}>Reopen</button>
          )}
          {ticket.status === "resolved" && (
            <button className="btn" onClick={() => setStatus("closed")}>Close</button>
          )}
          {ticket.status !== "resolved" && ticket.status !== "closed" && (
            <button className="btn primary" onClick={() => setResolveOpen(true)}>Resolve</button>
          )}
        </div>
      </div>

      <div className="detail-layout">
        <div className="stack">
          <div className="card">
            <h2 style={{ fontSize: 16 }}>{ticket.summary}</h2>
            <p style={{ whiteSpace: "pre-wrap" }}>{ticket.description}</p>
            <div className="field-grid">
              <div><div className="label">Category</div><div className="value">{ticket.category ?? "-"}</div></div>
              <div><div className="label">Channel</div><div className="value">{ticket.channel}</div></div>
              <div><div className="label">Department</div><div className="value">{ticket.requester_department ?? "-"}</div></div>
              <div><div className="label">Affected service</div><div className="value">{ticket.affected_service ?? "-"}</div></div>
              <div><div className="label">Assigned to</div><div className="value">{ticket.assigned_agent ?? "-"}</div></div>
              <div><div className="label">Created</div><div className="value">{new Date(ticket.created_at).toLocaleString()}</div></div>
            </div>
            {ticket.resolution_note && (
              <div className="mt16">
                <div className="section-title">Resolution</div>
                <div style={{ whiteSpace: "pre-wrap" }}>{ticket.resolution_note}</div>
              </div>
            )}
          </div>

          <div className="card">
            <div className="section-title">Work notes</div>
            {comments.length === 0 && <div className="muted">No notes yet.</div>}
            {comments.map((c) => (
              <div key={c.id} className="mt8" style={{ borderBottom: "1px solid var(--border)", paddingBottom: 8 }}>
                <span style={{ fontWeight: 600 }}>{c.author}</span>{" "}
                <span className="muted" style={{ fontSize: 12 }}>{new Date(c.created_at).toLocaleString()}</span>
                <div>{c.body}</div>
              </div>
            ))}
            <form onSubmit={addNote} className="chat-input mt8">
              <input value={noteInput} onChange={(e) => setNoteInput(e.target.value)}
                     placeholder="Add a work note" maxLength={5000} />
              <button className="btn">Add</button>
            </form>
          </div>
        </div>

        <div className="stack">
          <div className="card ai-card">
            <div className="section-title ai-title" style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
              <span>Investigator agent</span>
              {analysisRunning ? (
                <span className="live-pill"><span className="dot-live" />investigating</span>
              ) : (
                <button className="btn subtle" onClick={() => api.reanalyze(id).then(refresh)}>Re-run</button>
              )}
            </div>
            <AnalysisPanel analysis={ticket.analysis} status={ticket.analysis_status} onCitation={openCitation} />
            <div className="mt16">
              <div className="section-title">Decision trace</div>
              <ActivityFeed ticketId={id} active={analysisRunning} onFinished={refresh} />
            </div>
          </div>

          <div className="card">
            <div className="section-title">Similar past tickets</div>
            {similar.length === 0 && (
              <div className="muted">No sufficiently similar past tickets - this looks like a novel issue.</div>
            )}
            {similar.map((m) => (
              <div key={m.ticket_id} className="mt8" style={{ display: "flex", gap: 8, alignItems: "baseline" }}>
                <button className="btn subtle" onClick={() => onOpenTicket(m.ticket_id)}>#{m.ticket_id}</button>
                <span style={{ flex: 1 }}>{m.summary}</span>
                <span className="badge neutral">{Math.round(m.similarity * 100)}%</span>
              </div>
            ))}
          </div>

          <div className="card">
            <div className="section-title">Copilot</div>
            <Copilot ticketId={id} onAction={refresh} />
          </div>
        </div>
      </div>

      {resolveOpen && (
        <div className="modal-backdrop" onClick={() => setResolveOpen(false)}>
          <form className="card modal form-grid" onClick={(e) => e.stopPropagation()} onSubmit={submitResolve}>
            <h2 style={{ fontSize: 17 }}>Resolve ticket #{ticket.id}</h2>
            <div>
              <label>What fixed it? (min 10 characters - this becomes searchable knowledge)</label>
              <textarea value={resolutionNote} onChange={(e) => setResolutionNote(e.target.value)}
                        placeholder="Describe the root cause and the fix so the next engineer benefits" autoFocus />
            </div>
            <div className="muted" style={{ fontSize: 12 }}>
              The resolution will be distilled into a new knowledge base article automatically (learning loop).
            </div>
            <div style={{ display: "flex", gap: 8, justifyContent: "flex-end" }}>
              <button type="button" className="btn" onClick={() => setResolveOpen(false)}>Cancel</button>
              <button type="submit" className="btn primary" disabled={resolutionNote.trim().length < 10}>
                Resolve ticket
              </button>
            </div>
          </form>
        </div>
      )}

      {article && (
        <div className="modal-backdrop" onClick={() => setArticle(null)}>
          <div className="card modal" onClick={(e) => e.stopPropagation()}>
            <h2 style={{ fontSize: 16 }}>KB-{article.id}: {article.title}</h2>
            <div className="muted" style={{ fontSize: 12 }}>
              {article.category} | source: {article.created_from} | from tickets {article.source_ticket_ids.map((t) => "#" + t).join(", ")}
            </div>
            <div className="mt16"><div className="section-title">Symptom</div>{article.symptom}</div>
            <div className="mt16"><div className="section-title">Root cause</div>{article.root_cause}</div>
            <div className="mt16">
              <div className="section-title">Fix steps</div>
              <ol className="fix-steps">{article.fix_steps.map((s, i) => <li key={i}>{s}</li>)}</ol>
            </div>
            <div style={{ textAlign: "right" }} className="mt16">
              <button className="btn" onClick={() => setArticle(null)}>Close</button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
