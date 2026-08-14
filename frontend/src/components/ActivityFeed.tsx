import { useEffect, useRef, useState } from "react";
import { eventStream } from "../api";
import type { AgentEvent } from "../types";

export function ActivityFeed({ ticketId, active, onFinished }: {
  ticketId: number;
  active: boolean;
  onFinished: () => void;
}) {
  const [events, setEvents] = useState<AgentEvent[]>([]);
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    setEvents([]);
    const close = eventStream(
      ticketId,
      (e) => setEvents((prev) => [...prev, e]),
      onFinished,
    );
    return close;
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ticketId, active]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [events]);

  if (events.length === 0 && !active) {
    return <div className="spinner-note">No agent activity recorded.</div>;
  }

  return (
    <div className="feed">
      {events.map((e, i) => (
        <div key={i} className={"feed-item pulse" + (e.kind === "error" ? " error" : "")}>
          <span className="marker">{marker(e)}</span>
          <span>{text(e)}</span>
          <span className="time">{new Date(e.created_at).toLocaleTimeString()}</span>
        </div>
      ))}
      {active && (
        <div className="feed-item">
          <span className="marker">$</span>
          <span className="feed-cursor">_</span>
        </div>
      )}
      <div ref={bottomRef} />
    </div>
  );
}

function marker(e: AgentEvent): string {
  if (e.kind === "error") return "!";
  if (e.kind === "tool_call") return ">";
  if (e.kind === "tool_result") return "<";
  return "-";
}

function text(e: AgentEvent): string {
  if (e.kind === "tool_result") return e.payload.summary ?? "result received";
  return e.payload.text ?? e.payload.tool ?? "";
}
