"""Feedback Service: 👍👎 satisfaction after conversations"""
from datetime import datetime
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from app.core.database import Base
from app.models.models import Conversation, Widget
from sqlalchemy import Column, String, Boolean, DateTime, ForeignKey, Text, Integer
from sqlalchemy.dialects.postgresql import UUID
import uuid

def new_uuid():
    return str(uuid.uuid4())


class Feedback(Base):
    __tablename__ = "feedback"

    id = Column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    conversation_id = Column(UUID(as_uuid=False), ForeignKey("conversations.id"), nullable=True)
    widget_id = Column(UUID(as_uuid=False), ForeignKey("widgets.id"), nullable=True)
    org_id = Column(UUID(as_uuid=False), ForeignKey("organizations.id"), nullable=False)
    rating = Column(String(10), nullable=False)  # positive, negative
    comment = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


async def save_feedback(db: AsyncSession, conversation_id: str | None, widget_key: str,
                        org_id: str, rating: str, comment: str | None = None) -> Feedback:
    fb = Feedback(
        conversation_id=conversation_id,
        org_id=org_id,
        rating=rating,
        comment=comment,
    )
    if widget_key:
        result = await db.execute(select(Widget).where(Widget.widget_key == widget_key))
        widget = result.scalar_one_or_none()
        if widget:
            fb.widget_id = widget.id

    db.add(fb)
    await db.commit()
    await db.refresh(fb)
    return fb


async def get_satisfaction_stats(db: AsyncSession, org_id: str, days: int = 30) -> dict:
    since = datetime.utcnow()
    # simplified: all time
    result = await db.execute(
        select(
            Feedback.rating,
            func.count(Feedback.id),
        )
        .where(Feedback.org_id == org_id)
        .group_by(Feedback.rating)
    )
    counts = {row[0]: row[1] for row in result.all()}
    total = sum(counts.values())
    positive = counts.get("positive", 0)

    # Per-widget satisfaction
    widget_result = await db.execute(
        select(
            Widget.name,
            Feedback.rating,
            func.count(Feedback.id),
        )
        .join(Feedback, Feedback.widget_id == Widget.id)
        .where(Feedback.org_id == org_id)
        .group_by(Widget.name, Feedback.rating)
    )

    widget_stats = {}
    for row in widget_result.all():
        name = row[0]
        if name not in widget_stats:
            widget_stats[name] = {"positive": 0, "negative": 0, "total": 0}
        widget_stats[name][row[1]] = row[2]
        widget_stats[name]["total"] += row[2]

    return {
        "total_feedback": total,
        "positive": positive,
        "negative": counts.get("negative", 0),
        "satisfaction_rate": round(positive / total * 100, 1) if total > 0 else 0,
        "by_widget": [
            {"name": k, **v, "rate": round(v["positive"] / v["total"] * 100, 1) if v["total"] > 0 else 0}
            for k, v in widget_stats.items()
        ],
    }
