import { useEffect, useState } from "react";
import { api } from "./api";
import { TicketBoard } from "./components/TicketBoard";
import { TicketDetail } from "./components/TicketDetail";
import { KnowledgeBase } from "./components/KnowledgeBase";
import { Analytics } from "./components/Analytics";

type View = { name: "board" } | { name: "ticket"; id: number } | { name: "kb" } | { name: "analytics" };

export default function App() {
  const [view, setView] = useState<View>({ name: "board" });
  const [aiOk, setAiOk] = useState<boolean | null>(null);

  useEffect(() => {
    api.health().then((h) => setAiOk(h.ai_configured)).catch(() => setAiOk(false));
  }, []);

  const openTicket = (id: number) => setView({ name: "ticket", id });

  return (
    <>
      <header className="app-header">
        <div className="brand">
          Resolve<span>IQ</span>
        </div>
        <nav>
          <button className={view.name === "board" || view.name === "ticket" ? "active" : ""}
                  onClick={() => setView({ name: "board" })}>
            Tickets
          </button>
          <button className={view.name === "kb" ? "active" : ""} onClick={() => setView({ name: "kb" })}>
            Knowledge base
          </button>
          <button className={view.name === "analytics" ? "active" : ""} onClick={() => setView({ name: "analytics" })}>
            Analytics
          </button>
        </nav>
        <div className="ai-status">
          <span className={"dot " + (aiOk ? "ok" : "off")} />
          {aiOk === null ? "checking AI..." : aiOk ? "AI connected" : "AI offline - core features still work"}
        </div>
      </header>
      <main className="page">
        {view.name === "board" && <TicketBoard onOpen={openTicket} />}
        {view.name === "ticket" && (
          <TicketDetail id={view.id} onBack={() => setView({ name: "board" })} onOpenTicket={openTicket} />
        )}
        {view.name === "kb" && <KnowledgeBase />}
        {view.name === "analytics" && <Analytics />}
      </main>
    </>
  );
}
