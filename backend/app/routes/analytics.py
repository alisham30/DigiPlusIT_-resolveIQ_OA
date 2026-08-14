"""Small analytics endpoint: queue composition, monthly volume, SLA breach rates."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import SlaBreach, Ticket

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("/summary")
def summary(db: Session = Depends(get_db)):
    by_status = dict(db.query(Ticket.status, func.count()).group_by(Ticket.status).all())
    by_category = dict(
        db.query(Ticket.category, func.count()).filter(Ticket.category.isnot(None)).group_by(Ticket.category).all()
    )
    by_priority = dict(
        db.query(Ticket.priority, func.count()).filter(Ticket.priority.isnot(None)).group_by(Ticket.priority).all()
    )
    monthly = [
        {"month": m, "count": c}
        for m, c in db.query(func.strftime("%Y-%m", Ticket.created_at), func.count())
        .group_by(func.strftime("%Y-%m", Ticket.created_at))
        .order_by(func.strftime("%Y-%m", Ticket.created_at))
        .all()
    ]

    # Breach rate per priority: breached tickets / total tickets of that priority
    breach_ids = {r.ticket_id for r in db.query(SlaBreach).all()}
    breach_by_priority: dict[str, dict] = {}
    for priority, total in by_priority.items():
        breached = (
            db.query(func.count()).filter(Ticket.priority == priority, Ticket.id.in_(breach_ids)).scalar()
            if breach_ids
            else 0
        )
        breach_by_priority[priority] = {"total": total, "breached": breached,
                                        "rate": round(breached / total, 3) if total else 0}

    return {
        "by_status": by_status,
        "by_category": by_category,
        "by_priority": by_priority,
        "monthly_volume": monthly,
        "sla_breach_by_priority": breach_by_priority,
    }
