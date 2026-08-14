"""KB distiller: turns raw ticket history into clean knowledge base articles.

The dataset ships tickets and procedural work notes but no solution articles,
so the AI writes the knowledge base itself:

- bootstrap: reads batches of resolved tickets + their comments per category
  and distills reusable articles (symptom / root cause / fix steps, with the
  source ticket ids for provenance)
- learning loop: every resolved ticket in the live app is distilled into one
  new article, so the system gets smarter with use
"""
from __future__ import annotations

import json

from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from .. import config
from ..models import Comment, KBArticle, Ticket
from . import client as ai_client
from .client import AIUnavailable


class ArticleDraft(BaseModel):
    title: str = Field(max_length=200)
    symptom: str
    root_cause: str
    fix_steps: list[str] = Field(min_length=1, max_length=8)
    source_ticket_ids: list[int]


class ArticleBatch(BaseModel):
    articles: list[ArticleDraft] = Field(max_length=6)


DISTILL_PROMPT = """You are building a support knowledge base from raw ticket history.
Given a batch of resolved tickets (with their work notes), write reusable KB articles.

Rules:
- Merge tickets describing the same underlying problem into ONE article.
- Skip tickets with too little information to generalize.
- fix_steps must be concrete actions an engineer can follow.
- source_ticket_ids must list the ticket ids each article was derived from (only ids from this batch).
- 6 articles maximum per batch; fewer is fine."""


def _ticket_block(t: Ticket, comments: list[Comment]) -> str:
    notes = "; ".join(c.body for c in comments[:6]) or "none"
    return f"[Ticket {t.id}] {t.summary} | {t.description} | work notes: {notes}"


def distill_bootstrap(db: Session, per_category: int = 24, batch_size: int = 12) -> int:
    """Build the initial KB from seeded resolved tickets. Returns article count."""
    created = 0
    categories = [c[0] for c in db.query(Ticket.category).filter(Ticket.category.isnot(None)).distinct()]
    for category in categories:
        tickets = (
            db.query(Ticket)
            .filter(Ticket.category == category, Ticket.status.in_(("resolved", "closed")), Ticket.source == "seed")
            .limit(per_category)
            .all()
        )
        for i in range(0, len(tickets), batch_size):
            batch = tickets[i : i + batch_size]
            comment_map: dict[int, list[Comment]] = {}
            for t in batch:
                comment_map[t.id] = db.query(Comment).filter(Comment.ticket_id == t.id).limit(6).all()
            blocks = "\n".join(_ticket_block(t, comment_map[t.id]) for t in batch)
            try:
                resp = ai_client.client().beta.chat.completions.parse(
                    model=config.CHAT_MODEL,
                    messages=[
                        {"role": "system", "content": DISTILL_PROMPT},
                        {"role": "user", "content": f"Category: {category}\n\n{blocks}"},
                    ],
                    response_format=ArticleBatch,
                )
            except AIUnavailable:
                raise
            except Exception as e:
                print(f"  batch skipped ({category}): {e}")
                continue
            batch_ids = {t.id for t in batch}
            for draft in resp.choices[0].message.parsed.articles:
                sources = [tid for tid in draft.source_ticket_ids if tid in batch_ids]
                db.add(
                    KBArticle(
                        title=draft.title,
                        symptom=draft.symptom,
                        root_cause=draft.root_cause,
                        fix_steps_json=json.dumps(draft.fix_steps),
                        category=category,
                        source_ticket_ids_json=json.dumps(sources),
                        created_from="distiller",
                    )
                )
                created += 1
            db.commit()
            print(f"  {category}: {created} articles so far")
    embed_missing_articles(db)
    return created


def embed_missing_articles(db: Session) -> None:
    articles = db.query(KBArticle).filter(KBArticle.embedding_json.is_(None)).all()
    if not articles:
        return
    texts = [f"{a.title}\n{a.symptom}\n{a.root_cause}" for a in articles]
    for article, vec in zip(articles, ai_client.embed_texts(texts)):
        article.embedding_json = json.dumps(vec)
    db.commit()


class ResolutionArticle(BaseModel):
    title: str = Field(max_length=200)
    symptom: str
    root_cause: str
    fix_steps: list[str] = Field(min_length=1, max_length=8)
    worth_keeping: bool = Field(description="False if the resolution is too trivial or ticket-specific to reuse")


def distill_resolution(db: Session, ticket: Ticket) -> KBArticle | None:
    """Learning loop: turn one freshly resolved ticket into a KB article."""
    try:
        resp = ai_client.client().beta.chat.completions.parse(
            model=config.CHAT_MODEL,
            messages=[
                {
                    "role": "system",
                    "content": "Turn this resolved support ticket into one reusable KB article. "
                    "Set worth_keeping=false only if it cannot help future tickets.",
                },
                {
                    "role": "user",
                    "content": f"Ticket: {ticket.summary}\n{ticket.description}\nResolution: {ticket.resolution_note}",
                },
            ],
            response_format=ResolutionArticle,
        )
        draft = resp.choices[0].message.parsed
        if not draft.worth_keeping:
            return None
        article = KBArticle(
            title=draft.title,
            symptom=draft.symptom,
            root_cause=draft.root_cause,
            fix_steps_json=json.dumps(draft.fix_steps),
            category=ticket.category,
            source_ticket_ids_json=json.dumps([ticket.id]),
            created_from="resolution",
        )
    except AIUnavailable:
        # Degraded mode: keep the knowledge anyway, verbatim from the engineer.
        article = KBArticle(
            title=ticket.summary[:200],
            symptom=ticket.description[:1000],
            root_cause="See fix steps (recorded without AI assistance).",
            fix_steps_json=json.dumps([ticket.resolution_note]),
            category=ticket.category,
            source_ticket_ids_json=json.dumps([ticket.id]),
            created_from="resolution",
        )
    db.add(article)
    db.commit()
    try:
        embed_missing_articles(db)
    except AIUnavailable:
        pass
    return article
