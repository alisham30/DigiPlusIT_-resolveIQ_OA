import { useState } from "react";
import { api } from "../api";

export function NewTicketForm({ onClose, onCreated }: { onClose: () => void; onCreated: (id: number) => void }) {
  const [summary, setSummary] = useState("");
  const [description, setDescription] = useState("");
  const [channel, setChannel] = useState("portal");
  const [department, setDepartment] = useState("");
  const [service, setService] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (summary.trim().length < 5) return setError("Summary must be at least 5 characters.");
    if (description.trim().length < 10) return setError("Description must be at least 10 characters.");
    setBusy(true);
    setError("");
    try {
      const ticket = await api.createTicket({
        summary: summary.trim(),
        description: description.trim(),
        channel,
        requester_department: department.trim() || null,
        affected_service: service.trim() || null,
      });
      onCreated(ticket.id);
    } catch (err) {
      setError((err as Error).message);
      setBusy(false);
    }
  };

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <form className="card modal form-grid" onClick={(e) => e.stopPropagation()} onSubmit={submit}>
        <h2 style={{ fontSize: 17 }}>Submit a new ticket</h2>
        <div>
          <label>Summary</label>
          <input value={summary} onChange={(e) => setSummary(e.target.value)} maxLength={200}
                 placeholder="Short description of the problem" autoFocus />
        </div>
        <div>
          <label>Description</label>
          <textarea value={description} onChange={(e) => setDescription(e.target.value)} maxLength={5000}
                    placeholder="What happened? Since when? Who is affected? What did you already try?" />
        </div>
        <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr 1fr", gap: 10 }}>
          <div>
            <label>Channel</label>
            <select value={channel} onChange={(e) => setChannel(e.target.value)}>
              <option value="portal">Portal</option>
              <option value="email">Email</option>
              <option value="chat">Chat</option>
              <option value="phone">Phone</option>
            </select>
          </div>
          <div>
            <label>Department</label>
            <input value={department} onChange={(e) => setDepartment(e.target.value)} maxLength={60}
                   placeholder="e.g. Finance" />
          </div>
          <div>
            <label>Affected service</label>
            <input value={service} onChange={(e) => setService(e.target.value)} maxLength={60}
                   placeholder="e.g. VPN" />
          </div>
        </div>
        {error && <div className="form-error">{error}</div>}
        <div style={{ display: "flex", gap: 8, justifyContent: "flex-end" }}>
          <button type="button" className="btn" onClick={onClose}>Cancel</button>
          <button type="submit" className="btn primary" disabled={busy}>
            {busy ? "Creating..." : "Create ticket"}
          </button>
        </div>
        <div className="muted" style={{ fontSize: 12 }}>
          On creation the Investigator agent will analyze the ticket automatically - you can watch it work on the next screen.
        </div>
      </form>
    </div>
  );
}
