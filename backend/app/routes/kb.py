"""Knowledge base browsing and semantic search."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from ..ai import client as ai_client
from ..ai import vectors
from ..ai.client import AIUnavailable
from ..db import get_db
from ..models import KBArticle
from ..schemas import KBArticleOut

router = APIRouter(prefix="/kb", tags=["knowledge-base"])


@router.get("", response_model=list[KBArticleOut])
def list_articles(
    db: Session = Depends(get_db),
    category: str | None = Query(default=None),
    limit: int = Query(default=100, le=500),
):
    query = db.query(KBArticle)
    if category:
        query = query.filter(KBArticle.category == category)
    return query.order_by(KBArticle.created_at.desc()).limit(limit).all()


@router.get("/search")
def search_articles(q: str = Query(min_length=2, max_length=200), db: Session = Depends(get_db)):
    """Semantic search: finds articles by meaning, not keywords."""
    try:
        vec = ai_client.embed_one(q)
    except AIUnavailable:
        like = f"%{q}%"
        rows = (
            db.query(KBArticle)
            .filter(KBArticle.title.ilike(like) | KBArticle.symptom.ilike(like))
            .limit(5)
            .all()
        )
        return {"mode": "keyword-fallback",
                "results": [{"article": KBArticleOut.model_validate(a).model_dump(), "similarity": None} for a in rows]}
    hits = vectors.search_kb(db, vec, k=5)
    return {"mode": "semantic",
            "results": [{"article": KBArticleOut.model_validate(a).model_dump(), "similarity": round(s, 3)}
                        for a, s in hits]}


@router.get("/{article_id}", response_model=KBArticleOut)
def get_article(article_id: int, db: Session = Depends(get_db)):
    article = db.get(KBArticle, article_id)
    if article is None:
        raise HTTPException(404, f"KB article {article_id} not found")
    return article
