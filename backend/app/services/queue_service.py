"""Agent Queue: auto-distribution des visiteurs vers agents disponibles"""
from datetime import datetime
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_, update
from app.models.models import User, UserRole, Conversation, ConversationStatus, Widget


async def find_available_agent(db: AsyncSession, org_id: str, department_id: str | None = None) -> User | None:
    """Find the best available agent using least-load round-robin."""
    stmt = (
        select(User, func.count(Conversation.id).label("active_count"))
        .outerjoin(
            Conversation,
            and_(
                Conversation.assigned_agent_id == User.id,
                Conversation.status.in_([ConversationStatus.WAITING_HUMAN, ConversationStatus.WITH_HUMAN]),
            )
        )
        .where(
            User.org_id == org_id,
            User.is_active == True,
            User.is_online == True,
            User.role.in_([UserRole.AGENT, UserRole.ORG_ADMIN]),
        )
        .group_by(User.id)
        .order_by("active_count")
    )

    if department_id:
        stmt = stmt.where(User.department_id == department_id)

    result = await db.execute(stmt)
    agents = result.all()

    if not agents:
        return None

    # Return agent with fewest active conversations
    return agents[0][0]


async def assign_to_agent(db: AsyncSession, conversation_id: str, agent: User) -> Conversation:
    """Assign a waiting conversation to an agent."""
    result = await db.execute(select(Conversation).where(Conversation.id == conversation_id))
    conv = result.scalar_one_or_none()
    if not conv:
        raise ValueError("Conversation non trouvée")

    conv.assigned_agent_id = agent.id
    conv.status = ConversationStatus.WITH_HUMAN
    conv.updated_at = datetime.utcnow()
    await db.commit()
    await db.refresh(conv)
    return conv


async def get_queue_stats(db: AsyncSession, org_id: str) -> dict:
    """Get queue statistics: waiting visitors, available agents, wait times."""
    # Waiting count
    waiting_result = await db.execute(
        select(func.count(Conversation.id))
        .join(Widget)
        .where(
            Widget.org_id == org_id,
            Conversation.status == ConversationStatus.WAITING_HUMAN,
        )
    )
    waiting_count = waiting_result.scalar() or 0

    # Available agents
    agent_result = await db.execute(
        select(func.count(User.id))
        .where(
            User.org_id == org_id,
            User.is_active == True,
            User.is_online == True,
            User.role.in_([UserRole.AGENT, UserRole.ORG_ADMIN]),
        )
    )
    available = agent_result.scalar() or 0

    # Average wait time (minutes)
    wait_result = await db.execute(
        select(
            func.avg(
                func.extract("epoch", func.now() - Conversation.updated_at) / 60
            )
        )
        .join(Widget)
        .where(
            Widget.org_id == org_id,
            Conversation.status == ConversationStatus.WAITING_HUMAN,
        )
    )
    avg_wait = round(wait_result.scalar() or 0, 1)

    # Agent loads
    load_result = await db.execute(
        select(
            User.full_name,
            User.id,
            func.count(Conversation.id).label("load"),
        )
        .outerjoin(
            Conversation,
            and_(
                Conversation.assigned_agent_id == User.id,
                Conversation.status.in_([ConversationStatus.WAITING_HUMAN, ConversationStatus.WITH_HUMAN]),
            )
        )
        .where(
            User.org_id == org_id,
            User.is_active == True,
            User.role.in_([UserRole.AGENT, UserRole.ORG_ADMIN]),
        )
        .group_by(User.id, User.full_name)
    )
    agent_loads = [
        {"agent_id": row[1], "agent_name": row[0], "active_conversations": row[2]}
        for row in load_result.all()
    ]

    return {
        "waiting_visitors": waiting_count,
        "available_agents": available,
        "avg_wait_minutes": avg_wait,
        "agent_loads": agent_loads,
    }


async def auto_assign_queue(db: AsyncSession, org_id: str) -> list[dict]:
    """Auto-assign all waiting conversations to available agents. Called by cron/on agent login."""
    # Get waiting conversations
    conv_result = await db.execute(
        select(Conversation)
        .join(Widget)
        .where(
            Widget.org_id == org_id,
            Conversation.status == ConversationStatus.WAITING_HUMAN,
        )
        .order_by(Conversation.created_at)
    )
    waiting = conv_result.scalars().all()

    assigned = []
    for conv in waiting:
        agent = await find_available_agent(
            db, org_id,
            department_id=conv.widget.department_id if conv.widget else None,
        )
        if agent:
            await assign_to_agent(db, conv.id, agent)
            assigned.append({
                "conversation_id": conv.id,
                "agent_id": agent.id,
                "agent_name": agent.full_name,
            })

    return assigned
