"""CRM Service: contacts, tickets, pipeline, activity"""
from datetime import datetime
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_, or_
from app.models.crm_models import (
    Contact, Ticket, TicketReply, TicketNote, ContactActivity,
    TicketStatus, TicketPriority, TicketCategory,
)
from app.models.models import User, Organization


# ═══════════════════════════════════════════════
# CONTACTS
# ═══════════════════════════════════════════════

async def get_or_create_contact(db: AsyncSession, org_id: str, email: str | None = None,
                                 visitor_id: str | None = None, full_name: str | None = None,
                                 source: str = "widget") -> Contact:
    """Find existing contact or create a new one."""
    contact = None
    if email:
        result = await db.execute(
            select(Contact).where(Contact.org_id == org_id, Contact.email == email)
        )
        contact = result.scalar_one_or_none()
    if not contact and visitor_id:
        result = await db.execute(
            select(Contact).where(Contact.org_id == org_id, Contact.visitor_id == visitor_id)
        )
        contact = result.scalar_one_or_none()

    if not contact:
        contact = Contact(
            org_id=org_id,
            email=email,
            visitor_id=visitor_id,
            full_name=full_name,
            source=source,
        )
        db.add(contact)
        await db.commit()
        await db.refresh(contact)

        # Log activity
        await log_activity(db, contact.id, org_id, "contact_created",
                           f"Contact créé: {full_name or email or visitor_id}")

    return contact


async def list_contacts(db: AsyncSession, org_id: str, search: str | None = None,
                        tags: list[str] | None = None, limit: int = 50, offset: int = 0) -> list[dict]:
    """List contacts with ticket counts."""
    stmt = (
        select(
            Contact,
            func.count(Ticket.id).label("ticket_count"),
            func.max(Ticket.updated_at).label("last_activity"),
        )
        .outerjoin(Ticket, Ticket.contact_id == Contact.id)
        .where(Contact.org_id == org_id, Contact.is_active == True)
        .group_by(Contact.id)
        .order_by(func.max(Ticket.updated_at).desc().nulls_last())
    )

    if search:
        stmt = stmt.where(
            or_(
                Contact.full_name.ilike(f"%{search}%"),
                Contact.email.ilike(f"%{search}%"),
                Contact.company.ilike(f"%{search}%"),
                Contact.phone.ilike(f"%{search}%"),
            )
        )

    stmt = stmt.offset(offset).limit(limit)
    result = await db.execute(stmt)

    contacts = []
    for row in result.all():
        c = row[0]
        contacts.append({
            "id": c.id,
            "org_id": c.org_id,
            "email": c.email,
            "phone": c.phone,
            "full_name": c.full_name,
            "company": c.company,
            "tags": c.tags or [],
            "source": c.source,
            "visitor_id": c.visitor_id,
            "notes": c.notes,
            "ticket_count": row[1],
            "last_activity": row[2],
            "created_at": c.created_at,
            "updated_at": c.updated_at,
        })
    return contacts


async def get_contact_detail(db: AsyncSession, contact_id: str) -> dict | None:
    """Get contact with full timeline."""
    result = await db.execute(select(Contact).where(Contact.id == contact_id))
    contact = result.scalar_one_or_none()
    if not contact:
        return None

    # Get tickets
    ticket_result = await db.execute(
        select(Ticket).where(Ticket.contact_id == contact.id).order_by(Ticket.created_at.desc())
    )
    tickets = ticket_result.scalars().all()

    # Get activities
    activity_result = await db.execute(
        select(ContactActivity)
        .where(ContactActivity.contact_id == contact.id)
        .order_by(ContactActivity.created_at.desc())
        .limit(50)
    )
    activities = activity_result.scalars().all()

    return {
        "id": contact.id,
        "org_id": contact.org_id,
        "email": contact.email,
        "phone": contact.phone,
        "full_name": contact.full_name,
        "company": contact.company,
        "tags": contact.tags or [],
        "source": contact.source,
        "notes": contact.notes,
        "metadata": contact.metadata_ or {},
        "created_at": contact.created_at,
        "updated_at": contact.updated_at,
        "tickets": [
            {
                "id": t.id,
                "subject": t.subject,
                "status": t.status.value if t.status else "open",
                "priority": t.priority.value if t.priority else "medium",
                "created_at": t.created_at,
                "resolved_at": t.resolved_at,
            }
            for t in tickets
        ],
        "activities": [
            {
                "id": a.id,
                "activity_type": a.activity_type,
                "description": a.description,
                "created_at": a.created_at,
            }
            for a in activities
        ],
    }


async def update_contact(db: AsyncSession, contact_id: str, data: dict) -> Contact | None:
    result = await db.execute(select(Contact).where(Contact.id == contact_id))
    contact = result.scalar_one_or_none()
    if not contact:
        return None
    for key, value in data.items():
        if value is not None and hasattr(contact, key):
            setattr(contact, key, value)
    contact.updated_at = datetime.utcnow()
    await db.commit()
    await db.refresh(contact)
    return contact


# ═══════════════════════════════════════════════
# TICKETS
# ═══════════════════════════════════════════════

async def create_ticket(db: AsyncSession, org_id: str, data: dict, creator_id: str | None = None) -> Ticket:
    """Create a ticket. If email provided, auto-create or link contact."""
    contact_id = data.get("contact_id")

    if not contact_id and data.get("email"):
        contact = await get_or_create_contact(
            db, org_id,
            email=data["email"],
            full_name=data.get("full_name"),
            source="ticket",
        )
        contact_id = contact.id

    ticket = Ticket(
        org_id=org_id,
        contact_id=contact_id,
        subject=data["subject"],
        description=data.get("description"),
        priority=getattr(TicketPriority, data.get("priority", "medium").upper(), TicketPriority.MEDIUM),
        category=getattr(TicketCategory, data.get("category", "support").upper(), TicketCategory.SUPPORT),
        department_id=data.get("department_id"),
        tags=data.get("tags", []),
        source=data.get("source", "manual"),
        source_conversation_id=data.get("source_conversation_id"),
    )
    db.add(ticket)
    await db.commit()
    await db.refresh(ticket)

    if contact_id:
        await log_activity(db, contact_id, org_id, "ticket_created",
                           f"Ticket créé: {ticket.subject}")

    return ticket


async def list_tickets(db: AsyncSession, org_id: str, status: str | None = None,
                       priority: str | None = None, assigned_agent_id: str | None = None,
                       category: str | None = None, search: str | None = None,
                       limit: int = 50, offset: int = 0) -> list[dict]:
    """List tickets with joins."""
    stmt = (
        select(
            Ticket,
            Contact.full_name.label("contact_name"),
            Contact.email.label("contact_email"),
            User.full_name.label("agent_name"),
            func.count(TicketReply.id).label("reply_count"),
        )
        .outerjoin(Contact, Ticket.contact_id == Contact.id)
        .outerjoin(User, Ticket.assigned_agent_id == User.id)
        .outerjoin(TicketReply, TicketReply.ticket_id == Ticket.id)
        .where(Ticket.org_id == org_id)
        .group_by(Ticket.id, Contact.full_name, Contact.email, User.full_name)
        .order_by(Ticket.updated_at.desc())
    )

    if status:
        stmt = stmt.where(Ticket.status == status)
    if priority:
        stmt = stmt.where(Ticket.priority == priority)
    if assigned_agent_id:
        stmt = stmt.where(Ticket.assigned_agent_id == assigned_agent_id)
    if category:
        stmt = stmt.where(Ticket.category == category)
    if search:
        stmt = stmt.where(Ticket.subject.ilike(f"%{search}%"))

    stmt = stmt.offset(offset).limit(limit)
    result = await db.execute(stmt)

    tickets = []
    for row in result.all():
        t = row[0]
        tickets.append({
            "id": t.id,
            "org_id": t.org_id,
            "contact_id": t.contact_id,
            "contact_name": row[1],
            "contact_email": row[2],
            "assigned_agent_id": t.assigned_agent_id,
            "assigned_agent_name": row[3],
            "department_id": t.department_id,
            "subject": t.subject,
            "description": t.description,
            "status": t.status.value if t.status else "open",
            "priority": t.priority.value if t.priority else "medium",
            "category": t.category.value if t.category else "support",
            "tags": t.tags or [],
            "source": t.source,
            "source_conversation_id": t.source_conversation_id,
            "reply_count": row[4],
            "first_response_at": t.first_response_at,
            "resolved_at": t.resolved_at,
            "closed_at": t.closed_at,
            "created_at": t.created_at,
            "updated_at": t.updated_at,
        })
    return tickets


async def update_ticket(db: AsyncSession, ticket_id: str, data: dict, agent_id: str | None = None) -> Ticket | None:
    """Update ticket status, assignment, etc."""
    result = await db.execute(select(Ticket).where(Ticket.id == ticket_id))
    ticket = result.scalar_one_or_none()
    if not ticket:
        return None

    old_status = ticket.status

    for key, value in data.items():
        if value is not None and hasattr(ticket, key):
            if key == "status":
                value = getattr(TicketStatus, value.upper(), ticket.status)
            elif key == "priority":
                value = getattr(TicketPriority, value.upper(), ticket.priority)
            elif key == "category":
                value = getattr(TicketCategory, value.upper(), ticket.category)
            setattr(ticket, key, value)

    # Set timestamps
    new_status = ticket.status
    if old_status != new_status:
        now = datetime.utcnow()
        if new_status == TicketStatus.RESOLVED and not ticket.resolved_at:
            ticket.resolved_at = now
        elif new_status == TicketStatus.CLOSED and not ticket.closed_at:
            ticket.closed_at = now
        if old_status in (TicketStatus.OPEN,) and new_status == TicketStatus.IN_PROGRESS:
            if not ticket.first_response_at:
                ticket.first_response_at = now

    ticket.updated_at = datetime.utcnow()
    await db.commit()
    await db.refresh(ticket)

    if ticket.contact_id:
        await log_activity(db, ticket.contact_id, ticket.org_id, "ticket_updated",
                           f"Ticket '{ticket.subject}' → {ticket.status.value}")

    return ticket


async def get_ticket_detail(db: AsyncSession, ticket_id: str) -> dict | None:
    """Get ticket with all replies and notes."""
    result = await db.execute(select(Ticket).where(Ticket.id == ticket_id))
    ticket = result.scalar_one_or_none()
    if not ticket:
        return None

    # Contact
    contact_name = None
    contact_email = None
    if ticket.contact_id:
        c_result = await db.execute(select(Contact).where(Contact.id == ticket.contact_id))
        c = c_result.scalar_one_or_none()
        if c:
            contact_name = c.full_name
            contact_email = c.email

    # Agent name
    agent_name = None
    if ticket.assigned_agent_id:
        a_result = await db.execute(select(User).where(User.id == ticket.assigned_agent_id))
        a = a_result.scalar_one_or_none()
        if a:
            agent_name = a.full_name

    # Replies
    reply_result = await db.execute(
        select(TicketReply).where(TicketReply.ticket_id == ticket.id).order_by(TicketReply.created_at)
    )
    replies = reply_result.scalars().all()

    # Internal notes
    note_result = await db.execute(
        select(TicketNote).where(TicketNote.ticket_id == ticket.id).order_by(TicketNote.created_at)
    )
    notes = note_result.scalars().all()

    return {
        "id": ticket.id,
        "org_id": ticket.org_id,
        "contact_id": ticket.contact_id,
        "contact_name": contact_name,
        "contact_email": contact_email,
        "assigned_agent_id": ticket.assigned_agent_id,
        "assigned_agent_name": agent_name,
        "department_id": ticket.department_id,
        "subject": ticket.subject,
        "description": ticket.description,
        "status": ticket.status.value if ticket.status else "open",
        "priority": ticket.priority.value if ticket.priority else "medium",
        "category": ticket.category.value if ticket.category else "support",
        "tags": ticket.tags or [],
        "source": ticket.source,
        "first_response_at": ticket.first_response_at,
        "resolved_at": ticket.resolved_at,
        "closed_at": ticket.closed_at,
        "created_at": ticket.created_at,
        "updated_at": ticket.updated_at,
        "replies": [
            {
                "id": r.id,
                "author_type": r.author_type,
                "author_name": r.author.full_name if r.author else None,
                "content": r.content,
                "attachments": r.attachments or [],
                "created_at": r.created_at,
            }
            for r in replies
        ],
        "internal_notes": [
            {
                "id": n.id,
                "author_name": n.author.full_name if n.author else None,
                "content": n.content,
                "created_at": n.created_at,
            }
            for n in notes
        ],
    }


# ═══════════════════════════════════════════════
# TICKET REPLIES & NOTES
# ═══════════════════════════════════════════════

async def add_reply(db: AsyncSession, ticket_id: str, author_id: str | None,
                    author_type: str, content: str, attachments: list | None = None) -> TicketReply:
    reply = TicketReply(
        ticket_id=ticket_id,
        author_id=author_id,
        author_type=author_type,
        content=content,
        attachments=attachments or [],
    )
    db.add(reply)

    # Update ticket timestamp
    result = await db.execute(select(Ticket).where(Ticket.id == ticket_id))
    ticket = result.scalar_one_or_none()
    if ticket:
        ticket.updated_at = datetime.utcnow()
        # Auto-move from open to in_progress on first reply
        if ticket.status == TicketStatus.OPEN and author_type == "agent":
            ticket.status = TicketStatus.IN_PROGRESS
            if not ticket.first_response_at:
                ticket.first_response_at = datetime.utcnow()

    await db.commit()
    await db.refresh(reply)

    if ticket and ticket.contact_id:
        await log_activity(db, ticket.contact_id, ticket.org_id, "reply_added",
                           f"Réponse au ticket: {ticket.subject}")

    return reply


async def add_internal_note(db: AsyncSession, ticket_id: str, author_id: str, content: str) -> TicketNote:
    note = TicketNote(ticket_id=ticket_id, author_id=author_id, content=content)
    db.add(note)

    result = await db.execute(select(Ticket).where(Ticket.id == ticket_id))
    ticket = result.scalar_one_or_none()
    if ticket:
        ticket.updated_at = datetime.utcnow()

    await db.commit()
    await db.refresh(note)
    return note


# ═══════════════════════════════════════════════
# ACTIVITY
# ═══════════════════════════════════════════════

async def log_activity(db: AsyncSession, contact_id: str, org_id: str,
                       activity_type: str, description: str, metadata_: dict | None = None):
    activity = ContactActivity(
        contact_id=contact_id,
        org_id=org_id,
        activity_type=activity_type,
        description=description,
        metadata_=metadata_ or {},
    )
    db.add(activity)
    await db.commit()


# ═══════════════════════════════════════════════
# PIPELINE STATS
# ═══════════════════════════════════════════════

async def get_pipeline_stats(db: AsyncSession, org_id: str) -> dict:
    """Get pipeline statistics."""
    stmt = (
        select(Ticket.status, func.count(Ticket.id))
        .where(Ticket.org_id == org_id)
        .group_by(Ticket.status)
    )
    result = await db.execute(stmt)
    counts = {row[0]: row[1] for row in result.all()}

    # Avg resolution time
    avg_result = await db.execute(
        select(func.avg(
            func.extract("epoch", Ticket.resolved_at - Ticket.created_at) / 3600
        )).where(
            Ticket.org_id == org_id,
            Ticket.resolved_at.isnot(None),
            Ticket.resolved_at >= datetime.utcnow().isoformat()[:10],  # this month
        )
    )
    avg_hours = round(avg_result.scalar() or 0, 1)

    return {
        "open": counts.get(TicketStatus.OPEN, 0),
        "in_progress": counts.get(TicketStatus.IN_PROGRESS, 0),
        "waiting_customer": counts.get(TicketStatus.WAITING_CUSTOMER, 0),
        "resolved": counts.get(TicketStatus.RESOLVED, 0),
        "closed": counts.get(TicketStatus.CLOSED, 0),
        "total": sum(counts.values()),
        "avg_resolution_hours": avg_hours,
    }
