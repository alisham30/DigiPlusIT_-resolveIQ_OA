import type { Analysis } from "../types";
import { PriorityBadge } from "./badges";

function ConfidenceRing({ value }: { value: number }) {
  const r = 24;
  const c = 2 * Math.PI * r;
  const pct = Math.round(value * 100);
  return (
    <svg className="conf-ring" width="60" height="60" viewBox="0 0 60 60" role="img"
         aria-label={`Confidence ${pct} percent`}>
      <circle cx="30" cy="30" r={r} fill="none" stroke="var(--inset)" strokeWidth="5" />
      <circle cx="30" cy="30" r={r} fill="none" stroke="var(--ai)" strokeWidth="5" strokeLinecap="round"
              strokeDasharray={`${(pct / 100) * c} ${c}`} transform="rotate(-90 30 30)" />
      <text x="30" y="34" textAnchor="middle">{pct}%</text>
    </svg>
  );
}

export function AnalysisPanel({ analysis, status, onCitation }: {
  analysis: Analysis | null;
  status: string;
  onCitation: (articleId: number) => void;
}) {
  if (!analysis) {
    return (
      <div className="spinner-note">
        {status === "running" || status === "pending"
          ? "The Investigator agent is working on this ticket..."
          : status === "skipped"
            ? "AI analysis skipped (no API key configured). Core ticket management still works."
            : "No analysis available."}
      </div>
    );
  }

  return (
    <div>
      <div className="analysis-header">
        <ConfidenceRing value={analysis.confidence} />
        <div style={{ display: "flex", gap: 8, flexWrap: "wrap", alignItems: "center" }}>
          <span className="badge neutral">{analysis.category}</span>
          <PriorityBadge priority={analysis.priority} />
        </div>
      </div>

      {analysis.fallback && (
        <div className="warn-box">Basic analysis only - the Investigator agent was unavailable, a single-call triage ran instead.</div>
      )}
      {analysis.needs_human && !analysis.fallback && (
        <div className="warn-box">Low confidence or no supporting KB article found - needs human judgment.</div>
      )}

      <div className="mt16">
        <div className="section-title">Reasoning</div>
        <div>{analysis.reasoning}</div>
      </div>

      <div className="mt16">
        <div className="section-title">Probable root cause</div>
        <div>{analysis.probable_root_cause}</div>
      </div>

      <div className="mt16">
        <div className="section-title">
          Suggested fix plan
          {analysis.kb_citations.length > 0 && (
            <span style={{ textTransform: "none", letterSpacing: 0 }}>
              {" "}based on
              {analysis.kb_citations.map((id) => (
                <button key={id} className="citation" onClick={() => onCitation(id)} title="Open KB article">
                  KB-{id}
                </button>
              ))}
            </span>
          )}
        </div>
        <ol className="fix-steps">
          {analysis.fix_steps.map((s, i) => (
            <li key={i}>{s}</li>
          ))}
        </ol>
      </div>

      <div className="muted mt8" style={{ fontSize: 12 }}>
        Investigation used {analysis.moves_used} tool call{analysis.moves_used === 1 ? "" : "s"}.
      </div>
    </div>
  );
}
