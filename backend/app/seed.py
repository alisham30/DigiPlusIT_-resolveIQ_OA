"""Seed the database from the HuggingFace help-desk dataset.

Usage (from backend/):
    python -m app.seed             # download + seed + embeddings + KB distillation
    python -m app.seed --no-ai     # seed only, skip embeddings and KB (no key needed)
    python -m app.seed --tickets 300

Downloads are cached in backend/data/ so graders can run offline after the
first fetch (the repo may also ship the CSVs pre-downloaded).
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from datetime import datetime

import httpx

from . import config
from .ai import client as ai_client
from .ai import distiller
from .db import SessionLocal, init_db
from .models import Comment, KBArticle, SlaBreach, SupportAgent, Ticket

BASE_URL = "https://huggingface.co/datasets/mindweave/help-desk-tickets/resolve/main/data"
FILES = ["tickets.csv", "categories.csv", "agents.csv", "comments.csv", "sla_breaches.csv"]

STATUS_MAP = {"pending": "open", "in_progress": "in_progress", "resolved": "resolved", "closed": "closed"}


def download() -> None:
    config.DATA_DIR.mkdir(exist_ok=True)
    for name in FILES:
        path = config.DATA_DIR / name
        if path.exists():
            print(f"  {name}: cached")
            continue
        print(f"  {name}: downloading...")
        resp = httpx.get(f"{BASE_URL}/{name}", follow_redirects=True, timeout=60)
        resp.raise_for_status()
        path.write_bytes(resp.content)


def _read(name: str) -> list[dict]:
    with open(config.DATA_DIR / name, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _parse_dt(value: str) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.split(".")[0])
    except ValueError:
        return None


def seed(limit: int, use_ai: bool) -> None:
    init_db()
    db = SessionLocal()
    try:
        if db.query(Ticket).count() > 0:
            print("Database already seeded; delete servicedesk.db to reseed.")
            return

        categories = {row["id"]: row["name"] for row in _read("categories.csv")}

        for row in _read("agents.csv"):
            name = row.get("name") or list(row.values())[1]
            db.add(SupportAgent(name=name))

        agent_names = {row["id"]: (row.get("name") or list(row.values())[1]) for row in _read("agents.csv")}

        rows = _read("tickets.csv")[:limit]
        kept_ids: set[int] = set()
        for row in rows:
            tid = int(row["ticket_id"])
            kept_ids.add(tid)
            db.add(
                Ticket(
                    id=tid,
                    created_at=_parse_dt(row["created_at"]),
                    summary=row["summary"][:200],
                    description=row["description"],
                    status=STATUS_MAP.get(row["status"], "open"),
                    priority=row["priority"],
                    category=categories.get(row["category_id"]),
                    channel=row["channel"],
                    requester_department=row["requester_department"] or None,
                    affected_service=row["affected_service"] or None,
                    assigned_agent=agent_names.get(row["assigned_agent_id"]),
                    escalated=row["escalated"].strip().lower() == "true",
                    source="seed",
                    resolved_at=_parse_dt(row.get("resolved_at", "")),
                    analysis_status="skipped",
                )
            )
        db.commit()
        print(f"Seeded {len(rows)} tickets, {len(categories)} categories, {len(agent_names)} agents.")

        n_comments = 0
        for row in _read("comments.csv"):
            tid = int(row["ticket_id"])
            if tid in kept_ids:
                db.add(Comment(ticket_id=tid, author=agent_names.get(row.get("agent_id", ""), "agent"),
                               body=row["body"], created_at=_parse_dt(row.get("created_at", ""))))
                n_comments += 1
        db.commit()
        print(f"Seeded {n_comments} comments.")

        n_sla = 0
        for row in _read("sla_breaches.csv"):
            tid = int(row.get("ticket_id", 0) or 0)
            if tid in kept_ids:
                minutes = None
                for key, value in row.items():
                    if "minute" in key.lower() or "breach" in key.lower():
                        try:
                            minutes = float(value)
                            break
                        except (TypeError, ValueError):
                            continue
                db.add(SlaBreach(ticket_id=tid, breached_by_minutes=minutes))
                n_sla += 1
        db.commit()
        print(f"Seeded {n_sla} SLA breach records.")

        if not use_ai:
            print("Skipping embeddings and KB distillation (--no-ai).")
            return
        if not config.ai_available():
            print("OPENAI_API_KEY not set - skipping embeddings and KB distillation.")
            print("Set the key in backend/.env and rerun: python -m app.seed")
            return

        print("Embedding tickets (one-time, batched)...")
        tickets = db.query(Ticket).filter(Ticket.embedding_json.is_(None)).all()
        texts = [f"{t.summary}\n{t.description}" for t in tickets]
        for t, vec in zip(tickets, ai_client.embed_texts(texts)):
            t.embedding_json = json.dumps(vec)
        db.commit()
        print(f"Embedded {len(tickets)} tickets.")

        print("Distilling knowledge base from ticket history (AI, ~1-2 min)...")
        count = distiller.distill_bootstrap(db)
        print(f"Knowledge base ready: {count} articles ({db.query(KBArticle).count()} total).")
    finally:
        db.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--tickets", type=int, default=1000, help="how many dataset tickets to load")
    parser.add_argument("--no-ai", action="store_true", help="skip embeddings + KB distillation")
    args = parser.parse_args()
    print("Downloading dataset files...")
    try:
        download()
    except Exception as e:
        print(f"Download failed: {e}")
        sys.exit(1)
    seed(args.tickets, use_ai=not args.no_ai)
