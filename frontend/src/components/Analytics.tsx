import { useEffect, useState } from "react";
import { api } from "../api";
import type { AnalyticsSummary } from "../types";

export function Analytics() {
  const [data, setData] = useState<AnalyticsSummary | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    api.analytics().then(setData).catch((e) => setError(e.message));
  }, []);

  if (error) return <div className="warn-box">{error}</div>;
  if (!data) return <div className="empty">Loading analytics...</div>;

  const maxMonthly = Math.max(...data.monthly_volume.map((m) => m.count), 1);
  const maxCat = Math.max(...Object.values(data.by_category), 1);

  return (
    <div>
      <h1 style={{ fontSize: 20, marginBottom: 16 }}>Analytics</h1>
      <div className="stack">
        <div className="card">
          <div className="section-title">Ticket volume per month</div>
          <div className="muted" style={{ fontSize: 12, marginBottom: 10 }}>
            The spike is the dataset's simulated major outage - visible in the raw data.
          </div>
          {data.monthly_volume.map((m) => (
            <div className="bar-row" key={m.month}>
              <span>{m.month}</span>
              <div>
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
              <div className="bar-row" key={cat}>
                <span style={{ fontSize: 13 }}>{cat}</span>
                <div>
                  <div className="bar muted" style={{ width: `${(count / maxCat) * 100}%` }} />
                </div>
                <span className="count">{count}</span>
              </div>
            ))}
          </div>

          <div className="card">
            <div className="section-title">Status and priority</div>
            <table className="ticket-table">
              <thead><tr><th>Priority</th><th>Tickets</th><th>SLA breached</th><th>Breach rate</th></tr></thead>
              <tbody>
                {Object.entries(data.sla_breach_by_priority).sort().map(([p, row]) => (
                  <tr key={p} style={{ cursor: "default" }}>
                    <td>{p}</td>
                    <td>{row.total}</td>
                    <td>{row.breached}</td>
                    <td>{Math.round(row.rate * 100)}%</td>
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
