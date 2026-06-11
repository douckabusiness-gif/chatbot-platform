"""Chat routes: widget chat API + agent dashboard"""
from fastapi import APIRouter, Depends, HTTPException, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update
from app.core.database import get_db
from app.models.models import (
    Widget, Conversation, Message, User, KnowledgeBase,
    ConversationStatus,
)
from app.schemas.schemas import ChatRequest, ChatResponse, AgentReply
from app.services.rag_service import search_knowledge, generate_answer
from app.services.auth_deps import get_current_user, require_role
from app.services import crm_service

router = APIRouter(prefix="/chat", tags=["Chat"])


@router.post("/send", response_model=ChatResponse)
async def send_message(body: ChatRequest, db: AsyncSession = Depends(get_db)):
    """Public endpoint: visitor sends a message, bot RAG-replies."""
    # Validate widget
    result = await db.execute(select(Widget).where(
        Widget.widget_key == body.widget_key,
        Widget.is_active == True,
    ))
    widget = result.scalar_one_or_none()
    if not widget:
        raise HTTPException(status_code=404, detail="Widget invalide")

    # Get or create conversation
    if body.conversation_id:
        conv_result = await db.execute(
            select(Conversation).where(Conversation.id == body.conversation_id)
        )
        conv = conv_result.scalar_one_or_none()
        if not conv:
            raise HTTPException(status_code=404, detail="Conversation non trouvée")
    else:
        conv = Conversation(
            widget_id=widget.id,
            visitor_id=body.visitor_id,
            visitor_name=body.visitor_name,
            visitor_language=body.language,
        )
        db.add(conv)
        await db.commit()
        await db.refresh(conv)

        # Auto-create CRM contact
        try:
            await crm_service.get_or_create_contact(
                db, widget.org_id,
                visitor_id=body.visitor_id,
                full_name=body.visitor_name,
                source="widget",
            )
        except Exception:
            pass  # Don't break chat if CRM contact creation fails

    # Save visitor message
    visitor_msg = Message(
        conversation_id=conv.id,
        sender_type="visitor",
        content=body.message,
    )
    db.add(visitor_msg)
    await db.commit()

    # If already with a human agent, don't auto-reply
    if conv.status in (ConversationStatus.WITH_HUMAN, ConversationStatus.WAITING_HUMAN):
        return ChatResponse(
            conversation_id=conv.id,
            reply="Un agent humain vous répondra bientôt.",
            status=conv.status.value,
        )

    # RAG search
    sources = await search_knowledge(
        org_id=widget.org_id,
        query=body.message,
        language=body.language,
        department_id=widget.department_id,
    )

    # Try AI Agent first
    from app.services.agent_runner import run_agent
    from app.models.agent_models import AIAgent
    from sqlalchemy import select as sel

    agent_result = await db.execute(
        sel(AIAgent).where(
            AIAgent.org_id == widget.org_id,
            AIAgent.is_active == True,
            AIAgent.is_default == True,
        ).limit(1)
    )
    agent = agent_result.scalar_one_or_none()

    if agent:
        agent_response = await run_agent(
            user_message=body.message,
            agent_config={
                "persona": agent.persona,
                "tools": agent.tools or ["search_knowledge_base", "transfer_to_human"],
                "auto_handoff": agent.auto_handoff,
            },
            conversation_history=[],
            org_id=widget.org_id,
            department_id=widget.department_id or "",
            language=body.language,
        )
        reply = agent_response["content"]
        sources = agent_response.get("sources", [])
        need_human = agent_response.get("needs_human", False) or agent_response.get("action") == "transfer"
        tool_calls = agent_response.get("tool_calls", [])
    else:
        # Fallback: plain RAG
        sources = await search_knowledge(
            org_id=widget.org_id,
            query=body.message,
            language=body.language,
            department_id=widget.department_id,
        )
        reply = await generate_answer(body.message, sources, body.language)
        need_human = (
            not sources or
            "agent humain" in reply.lower() or
            "transférer" in reply.lower() or
            "transfer" in reply.lower()
        )
        tool_calls = []

    # Add satisfaction prompt
    bot_msg_count = len([m for m in conv.messages if m.sender_type == "bot"]) + 1 if conv.messages else 1
    if bot_msg_count % 5 == 0:
        reply += "\n\n👍👎 *Ce message vous a-t-il été utile ?*"

    # Save bot message
    bot_msg = Message(
        conversation_id=conv.id,
        sender_type="bot",
        content=reply,
        sources=[
            {"text": s["text"][:200], "doc_id": s["doc_id"]}
            for s in sources
        ] + [{"text": f"Tool: {tc['tool']}", "doc_id": tc.get('result', {}).get('ticket_id', 'tool')} for tc in tool_calls],
    )
    db.add(bot_msg)

    if need_human and conv.status == ConversationStatus.ACTIVE:
        conv.status = ConversationStatus.WAITING_HUMAN

    await db.commit()

    return ChatResponse(
        conversation_id=conv.id,
        reply=reply,
        sources=[
            {"text": s["text"][:200], "doc_id": s["doc_id"], "score": s["score"]}
            for s in sources
        ],
        status=conv.status.value,
    )


@router.get("/conversations")
async def list_conversations(
    status: str | None = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("super_admin", "org_admin", "department_head", "agent")),
):
    """Agent dashboard: list conversations for this org."""
    stmt = select(Conversation).join(Widget).where(Widget.org_id == current_user.org_id)
    if status:
        stmt = stmt.where(Conversation.status == status)
    stmt = stmt.order_by(Conversation.updated_at.desc()).limit(100)
    result = await db.execute(stmt)
    convs = result.scalars().all()
    return [
        {
            "id": c.id,
            "visitor_name": c.visitor_name,
            "visitor_language": c.visitor_language,
            "status": c.status.value,
            "assigned_agent_id": c.assigned_agent_id,
            "message_count": len(c.messages) if c.messages else 0,
            "last_message": c.messages[-1].content[:100] if c.messages else "",
            "created_at": c.created_at.isoformat(),
            "updated_at": c.updated_at.isoformat(),
        }
        for c in convs
    ]


@router.get("/conversations/{conv_id}/messages")
async def get_messages(
    conv_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(select(Conversation).where(Conversation.id == conv_id))
    conv = result.scalar_one_or_none()
    if not conv:
        raise HTTPException(status_code=404)

    return [
        {
            "id": m.id,
            "sender_type": m.sender_type,
            "content": m.content,
            "sources": m.sources,
            "created_at": m.created_at.isoformat(),
        }
        for m in conv.messages
    ]


@router.post("/agent/reply")
async def agent_reply(
    body: AgentReply,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("super_admin", "org_admin", "agent")),
):
    """Agent sends a message in a conversation."""
    result = await db.execute(select(Conversation).where(Conversation.id == body.conversation_id))
    conv = result.scalar_one_or_none()
    if not conv:
        raise HTTPException(status_code=404)

    # Assign to this agent
    conv.assigned_agent_id = current_user.id
    conv.status = ConversationStatus.WITH_HUMAN

    msg = Message(
        conversation_id=conv.id,
        sender_type="agent",
        sender_id=current_user.id,
        content=body.message,
    )
    db.add(msg)
    await db.commit()

    return {"status": "sent", "conversation_id": body.conversation_id}


@router.post("/agent/resolve")
async def resolve_conversation(
    conv_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("super_admin", "org_admin", "agent")),
):
    """Agent marks a conversation as resolved."""
    result = await db.execute(select(Conversation).where(Conversation.id == conv_id))
    conv = result.scalar_one_or_none()
    if not conv:
        raise HTTPException(status_code=404)

    conv.status = ConversationStatus.RESOLVED
    await db.commit()
    return {"status": "resolved"}
