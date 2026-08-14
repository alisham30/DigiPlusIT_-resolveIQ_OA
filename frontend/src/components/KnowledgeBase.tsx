import { useEffect, useState } from "react";
import { api } from "../api";
import { CATEGORIES, type KBArticle } from "../types";

export function KnowledgeBase() {
  const [articles, setArticles] = useState<KBArticle[]>([]);
  const [scores, setScores] = useState<Record<number, number | null>>({});
  const [category, setCategory] = useState("");
  const [q, setQ] = useState("");
  const [mode, setMode] = useState<"browse" | "search">("browse");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (mode === "browse") {
      setLoading(true);
      api.listKB(category || undefined).then(setArticles).finally(() => setLoading(false));
    }
  }, [category, mode]);

  const search = async (e: React.FormEvent) => {
    e.preventDefault();
    if (q.trim().length < 2) return;
    setLoading(true);
    setMode("search");
    const resp = await api.searchKB(q.trim());
    setArticles(resp.results.map((r) => r.article));
    setScores(Object.fromEntries(resp.results.map((r) => [r.article.id, r.similarity])));
    setLoading(false);
  };

  return (
    <div>
      <div className="toolbar">
        <h1 style={{ fontSize: 20, marginRight: "auto" }}>Knowledge base</h1>
        <form onSubmit={search} style={{ display: "flex", gap: 8 }}>
          <input type="search" placeholder="Semantic search, e.g. cannot reach internal sites" value={q}
                 onChange={(e) => setQ(e.target.value)} style={{ minWidth: 280 }} />
          <button className="btn primary">Search by meaning</button>
        </form>
        {mode === "search" && (
          <button className="btn" onClick={() => { setMode("browse"); setQ(""); }}>Clear</button>
        )}
        <select value={category} onChange={(e) => { setCategory(e.target.value); setMode("browse"); }}>
          <option value="">All categories</option>
          {CATEGORIES.map((c) => <option key={c}>{c}</option>)}
        </select>
      </div>

      {loading && <div className="empty">Loading...</div>}
      {!loading && articles.length === 0 && (
        <div className="empty">No articles yet. Run the seed script to distill the knowledge base.</div>
      )}

      <div className="kb-grid">
        {articles.map((a) => (
          <div key={a.id} className="card kb-card">
            <h3>KB-{a.id}: {a.title}</h3>
            <div className="meta">
              {a.category ?? "uncategorized"} |{" "}
              {a.created_from === "resolution"
                ? <span className="learned">learned from a live resolution</span>
                : "distilled from dataset history"}
              {mode === "search" && scores[a.id] != null && ` | ${Math.round((scores[a.id] as number) * 100)}% match`}
            </div>
            <div><strong>Symptom:</strong> {a.symptom}</div>
            <details className="mt8">
              <summary>Root cause and fix</summary>
              <div className="mt8"><strong>Root cause:</strong> {a.root_cause}</div>
              <ol className="fix-steps">{a.fix_steps.map((s, i) => <li key={i}>{s}</li>)}</ol>
              <div className="muted" style={{ fontSize: 12 }}>
                Sources: {a.source_ticket_ids.map((t) => "#" + t).join(", ") || "-"}
              </div>
            </details>
          </div>
        ))}
      </div>
    </div>
  );
}
