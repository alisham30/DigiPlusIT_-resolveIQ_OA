"""Cosine-similarity search over ticket and KB embeddings.

At this scale (~1k rows) a brute-force NumPy dot product is faster than the
overhead of a dedicated vector database, and keeps the stack dependency-free.
"""
from __future__ import annotations

import json

import numpy as np
from sqlalchemy.orm import Session

from ..models import KBArticle, Ticket


def _normalize(v: np.ndarray) -> np.ndarray:
    norms = np.linalg.norm(v, axis=-1, keepdims=True)
    norms[norms == 0] = 1.0
    return v / norms


def _search(rows: list[tuple[int, list[float]]], query: list[float], k: int) -> list[tuple[int, float]]:
    if not rows:
        return []
    ids = [r[0] for r in rows]
    matrix = _normalize(np.array([r[1] for r in rows], dtype=np.float32))
    q = _normalize(np.array(query, dtype=np.float32))
    scores = matrix @ q
    order = np.argsort(-scores)[:k]
    return [(ids[i], float(scores[i])) for i in order]


def search_tickets(
    db: Session, query_vec: list[float], k: int = 3,
    statuses: tuple[str, ...] | None = None, exclude_id: int | None = None,
) -> list[tuple[Ticket, float]]:
    q = db.query(Ticket.id, Ticket.embedding_json).filter(Ticket.embedding_json.isnot(None))
    if statuses:
        q = q.filter(Ticket.status.in_(statuses))
    if exclude_id is not None:
        q = q.filter(Ticket.id != exclude_id)
    rows = [(tid, json.loads(emb)) for tid, emb in q.all()]
    hits = _search(rows, query_vec, k)
    tickets = {t.id: t for t in db.query(Ticket).filter(Ticket.id.in_([h[0] for h in hits])).all()}
    return [(tickets[tid], score) for tid, score in hits if tid in tickets]


def search_kb(db: Session, query_vec: list[float], k: int = 3) -> list[tuple[KBArticle, float]]:
    q = db.query(KBArticle.id, KBArticle.embedding_json).filter(KBArticle.embedding_json.isnot(None))
    rows = [(aid, json.loads(emb)) for aid, emb in q.all()]
    hits = _search(rows, query_vec, k)
    articles = {a.id: a for a in db.query(KBArticle).filter(KBArticle.id.in_([h[0] for h in hits])).all()}
    return [(articles[aid], score) for aid, score in hits if aid in articles]
