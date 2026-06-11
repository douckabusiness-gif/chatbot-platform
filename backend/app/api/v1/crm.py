"""CRM API routes: Contacts + Tickets + Pipeline"""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import get_db
from app.models.models import User
from app.services.auth_deps import get_current_user, require_role
from app.services import crm_service

router = APIRouter(prefix="/crm", tags=["CRM"])


# ═══════════════════════════════════════════════════
# CONTACTS
# ═══════════════════════════════════════════════════

@router.get("/contacts")
async def list_contacts(
    search: str | None = None,
    tags: str | None = Query(None, description="Comma-separated tags"),
    limit: int = 50,
    offset: int = 0,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    tag_list = tags.split(",") if tags else None
    return await crm_service.list_contacts(
        db, current_user.org_id,
        search=search, tags=tag_list,
        limit=limit, offset=offset,
    )


@router.get("/contacts/{contact_id}")
async def get_contact(
    contact_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    contact = await crm_service.get_contact_detail(db, contact_id)
    if not contact:
        raise HTTPException(404, "Contact non trouvé")
    return contact


@router.patch("/contacts/{contact_id}")
async def update_contact(
    contact_id: str,
    body: dict,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    contact = await crm_service.update_contact(db, contact_id, body)
    if not contact:
        raise HTTPException(404, "Contact non trouvé")
    return {"id": contact.id, "status": "updated"}


@router.post("/contacts/merge")
async def merge_contacts(
    primary_id: str,
    secondary_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("super_admin", "org_admin")),
):
    """Merge two contacts: move all tickets from secondary to primary."""
    from app.models.crm_models import Ticket, TicketStatus
    from sqlalchemy import update

    # Move tickets
    await db.execute(
        update(Ticket).where(Ticket.contact_id == secondary_id).values(contact_id=primary_id)
    )
    # Deactivate secondary
    await crm_service.update_contact(db, secondary_id, {"is_active": False})
    await db.commit()
    return {"status": "merged", "primary_id": primary_id, "secondary_id": secondary_id}


# ═══════════════════════════════════════════════════
# TICKETS
# ═══════════════════════════════════════════════════

@router.post("/tickets", status_code=201)
async def create_ticket(
    body: dict,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    org_id = current_user.org_id or body.get("org_id")
    if not org_id:
        raise HTTPException(400, "org_id requis")
    ticket = await crm_service.create_ticket(db, org_id, body, current_user.id)
    # Return full ticket detail
    return await crm_service.get_ticket_detail(db, ticket.id)


@router.get("/tickets")
async def list_tickets(
    status: str | None = None,
    priority: str | None = None,
    assigned: str | None = None,
    category: str | None = None,
    search: str | None = None,
    limit: int = 50,
    offset: int = 0,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await crm_service.list_tickets(
        db, current_user.org_id,
        status=status, priority=priority,
        assigned_agent_id=assigned, category=category,
        search=search, limit=limit, offset=offset,
    )


@router.get("/tickets/{ticket_id}")
async def get_ticket(
    ticket_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ticket = await crm_service.get_ticket_detail(db, ticket_id)
    if not ticket:
        raise HTTPException(404, "Ticket non trouvé")
    return ticket


@router.patch("/tickets/{ticket_id}")
async def update_ticket(
    ticket_id: str,
    body: dict,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ticket = await crm_service.update_ticket(db, ticket_id, body, current_user.id)
    if not ticket:
        raise HTTPException(404)
    return await crm_service.get_ticket_detail(db, ticket_id)


# ═══════════════════════════════════════════════════
# REPLIES & NOTES
# ═══════════════════════════════════════════════════

@router.post("/tickets/{ticket_id}/replies", status_code=201)
async def add_reply(
    ticket_id: str,
    body: dict,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    reply = await crm_service.add_reply(
        db, ticket_id,
        author_id=current_user.id,
        author_type=body.get("author_type", "agent"),
        content=body["content"],
        attachments=body.get("attachments"),
    )
    return {"id": reply.id, "status": "sent"}


@router.post("/tickets/{ticket_id}/notes", status_code=201)
async def add_note(
    ticket_id: str,
    body: dict,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    note = await crm_service.add_internal_note(
        db, ticket_id,
        author_id=current_user.id,
        content=body["content"],
    )
    return {"id": note.id, "status": "saved"}


# ═══════════════════════════════════════════════════
# PIPELINE
# ═══════════════════════════════════════════════════

@router.get("/pipeline")
async def pipeline_stats(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await crm_service.get_pipeline_stats(db, current_user.org_id)
