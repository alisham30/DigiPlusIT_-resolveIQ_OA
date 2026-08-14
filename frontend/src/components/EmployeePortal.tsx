import { useState } from "react";
import { api } from "../api";
import type { Ticket } from "../types";
import { PriorityBadge, StatusBadge } from "./badges";

/* The employee-facing surface: no agent tooling, no AI jargon - just
   "report a problem" and "check my ticket". Served at /portal. */
export function EmployeePortal() {
  const [created, setCreated] = useState<Ticket | null>(null);

  return (
    <div style={{ maxWidth: 640, margin: "0 auto", padding: "48px 24px" }}>
      <div style={{ textAlign: "center", marginBottom: 32 }}>
        <div className="brand" style={{ fontSize: 24, fontWeight: 700 }}>
          Resolve<span style={{ color: "var(--ai)" }}>IQ</span> Help Desk
        </div>
        <p className="muted">Report an IT problem and our team will take it from there.</p>
      </div>

      {created ? (
        <SubmittedCard ticket={created} onAnother={() => setCreated(null)} />
      ) : (
        <PortalForm onCreated={setCreated} />
      )}

      <div className="card mt16">
        <div className="section-title">Check an existing ticket</div>
        <StatusLookup />
      </div>
    </div>
  );
}

function PortalForm({ onCreated }: { onCreated: (t: Ticket) => void }) {
  const [summary, setSummary] = useState("");
  const [description, setDescription] = useState("");
  const [department, setDepartment] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (summary.trim().length < 5) return setError("Please describe the problem in a few words (min 5 characters).");
    if (description.trim().length < 10) return setError("Please add some detail so we can help faster (min 10 characters).");
    setBusy(true);
    setError("");
    try {
      const ticket = await api.createTicket({
        summary: summary.trim(),
        description: description.trim(),
        channel: "portal",
        requester_department: department.trim() || null,
      });
      onCreated(ticket);
    } catch (err) {
      setError((err as Error).message);
      setBusy(false);
    }
  };

  return (
    <form className="card form-grid" onSubmit={submit}>
      <div>
        <label>What is the problem?</label>
        <input value={summary} onChange={(e) => setSummary(e.target.value)} maxLength={200}
               placeholder="e.g. I cannot connect to the VPN" autoFocus />
      </div>
      <div>
        <label>Tell us more</label>
        <textarea value={description} onChange={(e) => setDescription(e.target.value)} maxLength={5000}
                  placeholder="What happened? Since when? What did you already try?" />
      </div>
      <div>
        <label>Your department (optional)</label>
        <input value={department} onChange={(e) => setDepartment(e.target.value)} maxLength={60}
               placeholder="e.g. Finance" />
      </div>
      {error && <div className="form-error">{error}</div>}
      <button type="submit" className="btn primary" disabled={busy} style={{ padding: "11px" }}>
        {busy ? "Submitting..." : "Submit ticket"}
      </button>
    </form>
  );
}

function SubmittedCard({ ticket, onAnother }: { ticket: Ticket; onAnother: () => void }) {
  return (
    <div className="card" style={{ textAlign: "center", padding: 32 }}>
      <div style={{ fontSize: 17, fontWeight: 650, marginBottom: 8 }}>Ticket submitted</div>
      <div style={{ fontSize: 32, fontWeight: 700, color: "var(--accent)", marginBottom: 8 }}>#{ticket.id}</div>
      <p className="muted">
        Keep this number to check progress. Our support team has been notified and analysis of your issue has already started.
      </p>
      <button className="btn" onClick={onAnother}>Report another problem</button>
    </div>
  );
}

function StatusLookup() {
  const [idInput, setIdInput] = useState("");
  const [ticket, setTicket] = useState<Ticket | null>(null);
  const [error, setError] = useState("");

  const lookup = async (e: React.FormEvent) => {
    e.preventDefault();
    const id = parseInt(idInput, 10);
    if (Number.isNaN(id) || id <= 0) return setError("Please enter a valid ticket number.");
    setError("");
    try {
      setTicket(await api.getTicket(id));
    } catch {
      setTicket(null);
      setError(`Ticket #${id} was not found.`);
    }
  };

  return (
    <div>
      <form className="chat-input" onSubmit={lookup}>
        <input value={idInput} onChange={(e) => setIdInput(e.target.value)} placeholder="Ticket number, e.g. 1003"
               inputMode="numeric" />
        <button className="btn">Check status</button>
      </form>
      {error && <div className="form-error mt8">{error}</div>}
      {ticket && (
        <div className="mt16">
          <div style={{ display: "flex", gap: 8, alignItems: "center", flexWrap: "wrap" }}>
            <strong>#{ticket.id}</strong>
            <span>{ticket.summary}</span>
            <StatusBadge status={ticket.status} />
            <PriorityBadge priority={ticket.priority} />
          </div>
          {ticket.resolution_note && (
            <div className="mt8">
              <div className="section-title">How it was resolved</div>
              <div style={{ whiteSpace: "pre-wrap" }}>{ticket.resolution_note}</div>
            </div>
          )}
          {!ticket.resolution_note && (
            <p className="muted mt8">Your ticket is with the support team. Check back later for the resolution.</p>
          )}
        </div>
      )}
    </div>
  );
}
