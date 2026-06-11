"""WhatsApp Webhook + Management API"""
from fastapi import APIRouter, Request, Depends, HTTPException, Query
from fastapi.responses import PlainTextResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.core.database import get_db
from app.models.models import User, Widget, Conversation, Message, ConversationStatus
from app.models.whatsapp_models import WhatsAppConfig, WhatsAppConversation
from app.services.whatsapp_service import get_channel, register_channel
from app.services.rag_service import search_knowledge, generate_answer
from app.services.auth_deps import get_current_user, require_role
from app.services import crm_service

router = APIRouter(tags=["WhatsApp"])


# ═══════════════════════════════════════════════════
# MANAGEMENT API
# ═══════════════════════════════════════════════════

@router.post("/whatsapp/config", status_code=201)
async def create_whatsapp_config(
    body: dict,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("super_admin", "org_admin")),
):
    """Configure WhatsApp for an organization."""
    config = WhatsAppConfig(
        org_id=current_user.org_id,
        phone_number_id=body["phone_number_id"],
        phone_number=body["phone_number"],
        business_id=body.get("business_id", ""),
        access_token=body["access_token"],
        verify_token=body["verify_token"],
        welcome_message=body.get("welcome_message", "Bonjour ! Comment puis-je vous aider ?"),
        settings=body.get("settings", {}),
    )
    db.add(config)

    # Register channel
    register_channel(
        current_user.org_id,
        body["phone_number_id"],
        body["access_token"],
        body.get("business_id", ""),
    )

    await db.commit()
    await db.refresh(config)

    return {
        "id": config.id,
        "phone_number": config.phone_number,
        "webhook_url": f"/api/v1/whatsapp/webhook/{current_user.org_id}",
        "verify_token": config.verify_token,
    }


@router.get("/whatsapp/config")
async def get_whatsapp_config(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(WhatsAppConfig).where(WhatsAppConfig.org_id == current_user.org_id)
    )
    config = result.scalar_one_or_none()
    if not config:
        raise HTTPException(404, "WhatsApp non configuré")
    return {
        "id": config.id,
        "phone_number": config.phone_number,
        "is_active": config.is_active,
        "auto_reply_enabled": config.auto_reply_enabled,
        "webhook_url": f"/api/v1/whatsapp/webhook/{current_user.org_id}",
    }


@router.patch("/whatsapp/config")
async def update_whatsapp_config(
    body: dict,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("super_admin", "org_admin")),
):
    result = await db.execute(
        select(WhatsAppConfig).where(WhatsAppConfig.org_id == current_user.org_id)
    )
    config = result.scalar_one_or_none()
    if not config:
        raise HTTPException(404)
    for key, value in body.items():
        if hasattr(config, key):
            setattr(config, key, value)
    await db.commit()
    return {"status": "updated"}


# ═══════════════════════════════════════════════════
# WEBHOOK — Meta envoie les messages ici
# ═══════════════════════════════════════════════════

@router.get("/whatsapp/webhook/{org_id}")
async def verify_webhook(
    org_id: str,
    hub_mode: str = Query(alias="hub.mode", default=""),
    hub_verify_token: str = Query(alias="hub.verify_token", default=""),
    hub_challenge: str = Query(alias="hub.challenge", default=""),
    db: AsyncSession = Depends(get_db),
):
    """Meta verifies the webhook endpoint."""
    result = await db.execute(
        select(WhatsAppConfig).where(
            WhatsAppConfig.org_id == org_id,
            WhatsAppConfig.is_active == True,
        )
    )
    config = result.scalar_one_or_none()
    if not config:
        return PlainTextResponse("Not found", status_code=404)

    if hub_mode == "subscribe" and hub_verify_token == config.verify_token:
        return PlainTextResponse(hub_challenge, status_code=200)
    return PlainTextResponse("Forbidden", status_code=403)


@router.post("/whatsapp/webhook/{org_id}")
async def receive_webhook(
    org_id: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """Receive incoming WhatsApp messages from Meta."""
    body = await request.json()

    # Load config
    result = await db.execute(
        select(WhatsAppConfig).where(
            WhatsAppConfig.org_id == org_id,
            WhatsAppConfig.is_active == True,
        )
    )
    config = result.scalar_one_or_none()
    if not config:
        return {"status": "no_config"}

    # Register channel
    register_channel(org_id, config.phone_number_id, config.access_token)
    channel = get_channel(org_id)

    # Parse incoming messages
    entries = body.get("entry", [])
    for entry in entries:
        for change in entry.get("changes", []):
            messages = change.get("value", {}).get("messages", [])
            contacts = change.get("value", {}).get("contacts", [])

            for msg in messages:
                await handle_incoming_message(
                    db, org_id, config, channel,
                    msg, contacts,
                )

    return {"status": "ok"}


async def handle_incoming_message(
    db: AsyncSession,
    org_id: str,
    config: WhatsAppConfig,
    channel,
    msg: dict,
    contacts: list,
):
    """Process a single incoming WhatsApp message."""
    from_phone = msg.get("from", "")
    msg_id = msg.get("id", "")
    msg_type = msg.get("type", "text")

    if not from_phone:
        return

    # Mark as read
    await channel.mark_read(msg_id)

    # Get contact info
    contact_name = ""
    for c in contacts:
        if c.get("wa_id") == from_phone:
            contact_name = c.get("profile", {}).get("name", from_phone)
            break

    # Extract text
    text = ""
    if msg_type == "text":
        text = msg.get("text", {}).get("body", "")
    elif msg_type == "interactive":
        interactive = msg.get("interactive", {})
        if interactive.get("type") == "button_reply":
            text = interactive.get("button_reply", {}).get("id", "")
        elif interactive.get("type") == "list_reply":
            text = interactive.get("list_reply", {}).get("id", "")
        else:
            text = json.dumps(interactive)
    elif msg_type == "image":
        text = "[Image reçue]"
    elif msg_type == "document":
        text = "[Document reçu]"
    else:
        text = f"[{msg_type}]"

    if not text:
        return

    # Find or create WhatsApp conversation link
    wa_conv_result = await db.execute(
        select(WhatsAppConversation).where(
            WhatsAppConversation.org_id == org_id,
            WhatsAppConversation.wa_phone_number == from_phone,
            WhatsAppConversation.is_active == True,
        )
    )
    wa_conv = wa_conv_result.scalar_one_or_none()

    # Get or create internal conversation
    if wa_conv and wa_conv.conversation_id:
        conv_result = await db.execute(
            select(Conversation).where(Conversation.id == wa_conv.conversation_id)
        )
        conv = conv_result.scalar_one_or_none()
    else:
        conv = None

    if not conv:
        # Find a widget for this org
        widget_result = await db.execute(
            select(Widget).where(Widget.org_id == org_id, Widget.is_active == True).limit(1)
        )
        widget = widget_result.scalar_one_or_none()
        widget_id = widget.id if widget else None

        conv = Conversation(
            widget_id=widget_id or "00000000-0000-0000-0000-000000000000",
            visitor_id=f"wa_{from_phone}",
            visitor_name=contact_name or from_phone,
            visitor_language=config.settings.get("language", "fr"),
            status=ConversationStatus.ACTIVE,
        )
        db.add(conv)
        await db.commit()
        await db.refresh(conv)

        # Link WhatsApp
        wa_conv = WhatsAppConversation(
            wa_phone_number=from_phone,
            wa_profile_name=contact_name,
            conversation_id=conv.id,
            org_id=org_id,
        )
        db.add(wa_conv)
        await db.commit()

        # Auto-create CRM contact
        try:
            await crm_service.get_or_create_contact(
                db, org_id,
                full_name=contact_name,
                source="whatsapp",
            )
        except Exception:
            pass

    # Save visitor message
    visitor_msg = Message(
        conversation_id=conv.id,
        sender_type="visitor",
        content=f"[WhatsApp] {text}",
    )
    db.add(visitor_msg)
    await db.commit()

    # If auto-reply disabled or already with agent, skip
    if not config.auto_reply_enabled:
        return
    if conv.status in (ConversationStatus.WITH_HUMAN, ConversationStatus.WAITING_HUMAN):
        return

    # RAG search
    sources = await search_knowledge(
        org_id=org_id,
        query=text,
        language=config.settings.get("language", "fr"),
    )

    # Generate answer
    reply = await generate_answer(
        text, sources,
        config.settings.get("language", "fr"),
    )

    # Save bot message
    bot_msg = Message(
        conversation_id=conv.id,
        sender_type="bot",
        content=reply,
        sources=[{"text": s["text"][:200], "doc_id": s["doc_id"]} for s in sources],
    )
    db.add(bot_msg)
    await db.commit()

    # Send via WhatsApp
    await channel.send_text(from_phone, reply)

    # Human handoff
    need_human = (
        not sources or
        "agent" in reply.lower() or
        "transférer" in reply.lower()
    )
    if need_human and conv.status == ConversationStatus.ACTIVE:
        conv.status = ConversationStatus.WAITING_HUMAN
        await db.commit()


# ═══════════════════════════════════════════════════
# AGENT REPLY via WhatsApp
# ═══════════════════════════════════════════════════

@router.post("/whatsapp/reply")
async def agent_reply_whatsapp(
    body: dict,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("super_admin", "org_admin", "agent")),
):
    """Agent replies to a WhatsApp conversation."""
    conversation_id = body.get("conversation_id")
    message_text = body.get("message")

    if not conversation_id or not message_text:
        raise HTTPException(400, "conversation_id et message requis")

    # Get conversation
    conv_result = await db.execute(
        select(Conversation).where(Conversation.id == conversation_id)
    )
    conv = conv_result.scalar_one_or_none()
    if not conv:
        raise HTTPException(404, "Conversation non trouvée")

    # Get WhatsApp link
    wa_result = await db.execute(
        select(WhatsAppConversation).where(
            WhatsAppConversation.conversation_id == conversation_id,
        )
    )
    wa_conv = wa_result.scalar_one_or_none()

    # Send via WhatsApp
    if wa_conv:
        channel = get_channel(current_user.org_id)
        if channel:
            try:
                await channel.send_text(wa_conv.wa_phone_number, message_text)
            except Exception as e:
                raise HTTPException(500, f"Erreur WhatsApp: {e}")

    # Save message
    msg = Message(
        conversation_id=conv.id,
        sender_type="agent",
        sender_id=current_user.id,
        content=message_text,
    )
    conv.assigned_agent_id = current_user.id
    conv.status = ConversationStatus.WITH_HUMAN
    db.add(msg)
    await db.commit()

    return {"status": "sent", "channel": "whatsapp"}
