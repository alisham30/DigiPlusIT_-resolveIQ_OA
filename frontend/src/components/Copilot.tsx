import { useRef, useState } from "react";
import { api } from "../api";
import type { ChatMsg } from "../types";

interface Bubble extends ChatMsg {
  actions?: string[];
}

export function Copilot({ ticketId, onAction }: { ticketId: number; onAction: () => void }) {
  const [messages, setMessages] = useState<Bubble[]>([]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const bottomRef = useRef<HTMLDivElement>(null);

  const send = async (e: React.FormEvent) => {
    e.preventDefault();
    const question = input.trim();
    if (!question || busy) return;
    const next: Bubble[] = [...messages, { role: "user", content: question }];
    setMessages(next);
    setInput("");
    setBusy(true);
    try {
      const resp = await api.chat(
        ticketId,
        next.map(({ role, content }) => ({ role, content })),
      );
      setMessages([...next, { role: "assistant", content: resp.reply, actions: resp.actions }]);
      if (resp.actions.length > 0) onAction();
    } catch (err) {
      setMessages([...next, { role: "assistant", content: "Copilot unavailable: " + (err as Error).message }]);
    } finally {
      setBusy(false);
      setTimeout(() => bottomRef.current?.scrollIntoView({ behavior: "smooth" }), 50);
    }
  };

  return (
    <div className="chat-box">
      {messages.length === 0 && (
        <div className="muted" style={{ fontSize: 13 }}>
          Ask about this ticket. The copilot searches real data and can act, e.g.:
          <div className="mt8">"Have we seen this issue before?"</div>
          <div>"What fixed the closest past case?"</div>
          <div>"Raise priority to P2 because an exec is affected"</div>
        </div>
      )}
      <div className="chat-messages">
        {messages.map((m, i) => (
          <div key={i} style={{ display: "contents" }}>
            <div className={"chat-bubble " + m.role}>{m.content}</div>
            {m.actions && m.actions.length > 0 && (
              <div className="chat-bubble actions">Actions taken: {m.actions.join(", ")}</div>
            )}
          </div>
        ))}
        {busy && <div className="chat-bubble assistant spinner-note">Working (may call tools)...</div>}
        <div ref={bottomRef} />
      </div>
      <form className="chat-input" onSubmit={send}>
        <input value={input} onChange={(e) => setInput(e.target.value)} placeholder="Ask the copilot..."
               maxLength={2000} disabled={busy} />
        <button className="btn primary" disabled={busy || !input.trim()}>Send</button>
      </form>
    </div>
  );
}
