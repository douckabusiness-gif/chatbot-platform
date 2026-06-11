"""Analytics service: conversation metrics, satisfaction tracking"""
from datetime import datetime, timedelta
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, cast, Date
from app.models.models import Conversation, Message, Widget, Organization, ConversationStatus


async def get_org_analytics(db: AsyncSession, org_id: str, days: int = 30) -> dict:
    """Get analytics dashboard data for an organization."""
    since = datetime.utcnow() - timedelta(days=days)

    # Total conversations
    total_result = await db.execute(
        select(func.count(Conversation.id))
        .join(Widget)
        .where(Widget.org_id == org_id, Conversation.created_at >= since)
    )
    total = total_result.scalar() or 0

    # By status
    active_result = await db.execute(
        select(func.count(Conversation.id))
        .join(Widget)
        .where(
            Widget.org_id == org_id,
            Conversation.status == ConversationStatus.ACTIVE,
            Conversation.created_at >= since,
        )
    )

    waiting_result = await db.execute(
        select(func.count(Conversation.id))
        .join(Widget)
        .where(
            Widget.org_id == org_id,
            Conversation.status == ConversationStatus.WAITING_HUMAN,
            Conversation.created_at >= since,
        )
    )

    resolved_result = await db.execute(
        select(func.count(Conversation.id))
        .join(Widget)
        .where(
            Widget.org_id == org_id,
            Conversation.status == ConversationStatus.RESOLVED,
            Conversation.created_at >= since,
        )
    )

    # Messages per day (last 7 days)
    daily_result = await db.execute(
        select(
            cast(Conversation.created_at, Date).label("day"),
            func.count(Conversation.id).label("count"),
        )
        .join(Widget)
        .where(Widget.org_id == org_id, Conversation.created_at >= datetime.utcnow() - timedelta(days=7))
        .group_by("day")
        .order_by("day")
    )
    daily = [{"day": str(row[0]), "count": row[1]} for row in daily_result.all()]

    # Average resolution time (in minutes)
    avg_time_result = await db.execute(
        select(func.avg(
            func.extract("epoch", Conversation.updated_at - Conversation.created_at) / 60
        ))
        .join(Widget)
        .where(
            Widget.org_id == org_id,
            Conversation.status == ConversationStatus.RESOLVED,
            Conversation.created_at >= since,
        )
    )
    avg_resolution = round(avg_time_result.scalar() or 0, 1)

    # Bot vs human messages
    bot_msg_result = await db.execute(
        select(func.count(Message.id))
        .join(Conversation)
        .join(Widget)
        .where(
            Widget.org_id == org_id,
            Message.sender_type == "bot",
            Message.created_at >= since,
        )
    )

    human_msg_result = await db.execute(
        select(func.count(Message.id))
        .join(Conversation)
        .join(Widget)
        .where(
            Widget.org_id == org_id,
            Message.sender_type == "agent",
            Message.created_at >= since,
        )
    )

    visitor_msg_result = await db.execute(
        select(func.count(Message.id))
        .join(Conversation)
        .join(Widget)
        .where(
            Widget.org_id == org_id,
            Message.sender_type == "visitor",
            Message.created_at >= since,
        )
    )

    # Top KB documents used
    # (simplified — counts sources field mentions)
    result = await db.execute(
        select(Message.sources)
        .join(Conversation)
        .join(Widget)
        .where(
            Widget.org_id == org_id,
            Message.sender_type == "bot",
            Message.created_at >= since,
        )
    )

    doc_usage = {}
    for (sources,) in result.all():
        if sources:
            for s in sources:
                doc_id = s.get("doc_id", "unknown")
                doc_usage[doc_id] = doc_usage.get(doc_id, 0) + 1

    top_docs = sorted(doc_usage.items(), key=lambda x: x[1], reverse=True)[:5]

    return {
        "period_days": days,
        "total_conversations": total,
        "active": active_result.scalar() or 0,
        "waiting_human": waiting_result.scalar() or 0,
        "resolved": resolved_result.scalar() or 0,
        "resolution_rate": round((resolved_result.scalar() or 0) / total * 100, 1) if total > 0 else 0,
        "avg_resolution_minutes": avg_resolution,
        "bot_messages": bot_msg_result.scalar() or 0,
        "human_messages": human_msg_result.scalar() or 0,
        "visitor_messages": visitor_msg_result.scalar() or 0,
        "daily_conversations": daily,
        "top_kb_sources": [{"doc_id": d, "count": c} for d, c in top_docs],
    }
