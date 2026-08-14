import { useEffect, useState } from "react";
import { api } from "../api";
import type { AnalyticsSummary } from "../types";

export function Analytics() {
  const [data, setData] = useState<AnalyticsSummary | null>(null);
  const [kbCount, setKbCount] = useState<number | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    api.analytics().then(setData).catch((e) => setError(e.message));
    api.listKB().then((a) => setKbCount(a.length)).catch(() => {});
  }, []);

  if (error) return <div className="warn-box">{error}</div>;
  if (!data) return <div className="empty">Loading analytics...</div>;

  const total = Object.values(data.by_status).reduce((a, b) => a + b, 0);
  const resolved = (data.by_status.resolved ?? 0) + (data.by_status.closed ?? 0);
  const breaches = Object.values(data.sla_breach_by_priority).reduce((a, r) => a + r.breached, 0);
  const maxMonthly = Math.max(...data.monthly_volume.map((m) => m.count), 1);
  const maxCat = Math.max(...Object.values(data.by_category), 1);

  return (
    <div>
      <h1 style={{ fontSize: 20, marginBottom: 16 }}>Analytics</h1>

      <div className="tiles">
        <div className="tile">
          <div className="k">Total tickets</div>
          <div className="v">{total}</div>
          <div className="s">seeded history + live</div>
        </div>
        <div className="tile">
          <div className="k">Resolution rate</div>
          <div className="v">{total ? Math.round((resolved / total) * 100) : 0}%</div>
          <div className="s">{resolved} resolved or closed</div>
        </div>
        <div className="tile">
          <div className="k">SLA breaches</div>
          <div className="v">{breaches}</div>
          <div className="s">from dataset history</div>
        </div>
        <div className="tile ai-tile">
          <div className="k">Knowledge articles</div>
          <div className="v">{kbCount ?? "-"}</div>
          <div className="s">written by the AI</div>
        </div>
      </div>

      <div className="stack">
        <div className="card">
          <div className="section-title">Ticket volume per month</div>
          <div className="muted" style={{ fontSize: 12, marginBottom: 12 }}>
            Intake volume across seeded dataset history and live tickets.
          </div>
          {data.monthly_volume.map((m) => (
            <div className="bar-row" key={m.month} title={`${m.month}: ${m.count} tickets`}>
              <span className="lbl">{m.month}</span>
              <div className="bar-track">
                <div className="bar" style={{ width: `${(m.count / maxMonthly) * 100}%` }} />
              </div>
              <span className="count">{m.count}</span>
            </div>
          ))}
        </div>

        <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 16 }}>
          <div className="card">
            <div className="section-title">By category</div>
            {Object.entries(data.by_category).sort((a, b) => b[1] - a[1]).map(([cat, count]) => (
              <div className="bar-row" key={cat} title={`${cat}: ${count} tickets`}>
                <span className="lbl">{cat}</span>
                <div className="bar-track">
                  <div className="bar" style={{ width: `${(count / maxCat) * 100}%` }} />
                </div>
                <span className="count">{count}</span>
              </div>
            ))}
          </div>

          <div className="card">
            <div className="section-title">SLA breach rate by priority</div>
            <table className="ticket-table">
              <thead><tr><th>Priority</th><th>Tickets</th><th>Breached</th><th>Rate</th></tr></thead>
              <tbody>
                {Object.entries(data.sla_breach_by_priority).sort().map(([p, row]) => (
                  <tr key={p} style={{ cursor: "default" }}>
                    <td><span className={"badge " + p.toLowerCase()}>{p}</span></td>
                    <td className="num">{row.total}</td>
                    <td className="num">{row.breached}</td>
                    <td className="num">{Math.round(row.rate * 100)}%</td>
                  </tr>
                ))}
              </tbody>
            </table>
            <div className="mt16">
              {Object.entries(data.by_status).map(([s, c]) => (
                <span key={s} className={"badge " + s} style={{ marginRight: 8 }}>
                  {s.replace("_", " ")}: {c}
                </span>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
