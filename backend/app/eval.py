"""Evaluate AI triage accuracy against the dataset's real labels.

The seeded tickets carry ground-truth category and priority from the dataset.
We hide those labels, ask the model to classify, and score the answers.

Usage (from backend/):  python -m app.eval --n 100
"""
from __future__ import annotations

import argparse
import random
from collections import Counter

from .ai.fallback import fallback_triage
from .db import SessionLocal, init_db
from .models import Ticket

PRIORITY_ORDER = {"P1": 1, "P2": 2, "P3": 3, "P4": 4}


def run_eval(n: int, seed: int = 42) -> None:
    init_db()
    db = SessionLocal()
    try:
        labeled = (
            db.query(Ticket)
            .filter(Ticket.source == "seed", Ticket.category.isnot(None), Ticket.priority.isnot(None))
            .all()
        )
        if not labeled:
            print("No seeded tickets found. Run: python -m app.seed")
            return
        random.Random(seed).shuffle(labeled)
        sample = labeled[:n]

        cat_hits = 0
        pri_hits = 0
        pri_close = 0  # within one level, e.g. predicted P2 for a P3
        confusions: Counter[tuple[str, str]] = Counter()

        for i, ticket in enumerate(sample, 1):
            try:
                result = fallback_triage(ticket)
            except Exception as e:
                print(f"  [{i}] skipped ({type(e).__name__})")
                continue
            cat_ok = result["category"] == ticket.category
            pri_ok = result["priority"] == ticket.priority
            cat_hits += cat_ok
            pri_hits += pri_ok
            if abs(PRIORITY_ORDER[result["priority"]] - PRIORITY_ORDER[ticket.priority]) <= 1:
                pri_close += 1
            if not cat_ok:
                confusions[(ticket.category, result["category"])] += 1
            print(f"  [{i}/{len(sample)}] #{ticket.id} cat {'OK ' if cat_ok else 'MISS'} pri {'OK' if pri_ok else 'MISS'}")

        total = len(sample)
        print("\n=== Triage evaluation ===")
        print(f"Sample size:        {total}")
        print(f"Category accuracy:  {cat_hits / total:.1%}")
        print(f"Priority accuracy:  {pri_hits / total:.1%} exact, {pri_close / total:.1%} within one level")
        if confusions:
            print("Top category confusions (truth -> predicted):")
            for (truth, pred), count in confusions.most_common(5):
                print(f"  {truth} -> {pred}: {count}")
    finally:
        db.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--n", type=int, default=50)
    args = parser.parse_args()
    run_eval(args.n)
