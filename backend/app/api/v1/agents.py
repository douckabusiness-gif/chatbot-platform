"""AI Agent Management API — CRUD for agent configs + execution"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.core.database import get_db
from app.models.agent_models import AIAgent
from app.models.models import User, Widget, Organization
from app.models.whatsapp_models import WhatsAppConversation
from app.services.auth_deps import get_current_user, require_role
from app.services.agent_tools import AgentToolkit
from app.services.agent_runner import run_agent

router = APIRouter(prefix="/agents", tags=["AI Agents"])


# ── Agent CRUD ──
@router.post("", status_code=201)
async def create_agent(body: dict, db: AsyncSession = Depends(get_db),
                       current_user: User = Depends(require_role("super_admin", "org_admin"))):
    agent = AIAgent(
        org_id=current_user.org_id,
        name=body["name"],
        description=body.get("description", ""),
        persona=body.get("persona", "Tu es un assistant clientèle professionnel et utile."),
        tools=body.get("tools", ["search_knowledge_base", "transfer_to_human"]),
        kb_ids=body.get("kb_ids", []),
        language=body.get("language", "fr"),
        is_active=body.get("is_active", True),
        is_default=body.get("is_default", False),
        auto_handoff=body.get("auto_handoff", True),
        handoff_threshold=body.get("handoff_threshold", "medium"),
        trigger_keywords=body.get("trigger_keywords", []),
        priority=body.get("priority", 0),
        widget_id=body.get("widget_id"),
        department_id=body.get("department_id"),
    )
    db.add(agent)

    # If default, unset other defaults
    if agent.is_default:
        from sqlalchemy import update
        await db.execute(
            update(AIAgent).where(AIAgent.org_id == current_user.org_id, AIAgent.id != agent.id)
            .values(is_default=False)
        )

    await db.commit()
    await db.refresh(agent)
    return {
        "id": agent.id, "name": agent.name, "persona": agent.persona,
        "tools": agent.tools, "language": agent.language,
        "is_active": agent.is_active, "is_default": agent.is_default,
    }


@router.get("")
async def list_agents(db: AsyncSession = Depends(get_db),
                      current_user: User = Depends(get_current_user)):
    result = await db.execute(
        select(AIAgent).where(AIAgent.org_id == current_user.org_id).order_by(AIAgent.priority.desc())
    )
    agents = result.scalars().all()
    return [{
        "id": a.id, "name": a.name, "description": a.description,
        "persona": a.persona, "tools": a.tools, "language": a.language,
        "is_active": a.is_active, "is_default": a.is_default,
        "auto_handoff": a.auto_handoff, "trigger_keywords": a.trigger_keywords,
        "priority": a.priority, "widget_id": a.widget_id,
        "department_id": a.department_id, "created_at": a.created_at.isoformat(),
    } for a in agents]


@router.get("/tools")
async def list_available_tools(current_user: User = Depends(get_current_user)):
    """List all available tools that can be assigned to agents."""
    tools = AgentToolkit.get_all()
    return [{
        "name": t.name,
        "description": t.description,
        "parameters": t.parameters,
        "requires_confirmation": t.requires_confirmation,
    } for t in tools]


@router.get("/{agent_id}")
async def get_agent(agent_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(AIAgent).where(AIAgent.id == agent_id))
    agent = result.scalar_one_or_none()
    if not agent:
        raise HTTPException(404, "Agent non trouvé")
    return {
        "id": agent.id, "name": agent.name, "description": agent.description,
        "persona": agent.persona, "tools": agent.tools,
        "kb_ids": agent.kb_ids, "language": agent.language,
        "is_active": agent.is_active, "is_default": agent.is_default,
        "auto_handoff": agent.auto_handoff, "handoff_threshold": agent.handoff_threshold,
        "trigger_keywords": agent.trigger_keywords, "priority": agent.priority,
        "widget_id": agent.widget_id, "department_id": agent.department_id,
        "settings": agent.settings, "created_at": agent.created_at.isoformat(),
    }


@router.patch("/{agent_id}")
async def update_agent(agent_id: str, body: dict, db: AsyncSession = Depends(get_db),
                       current_user: User = Depends(require_role("super_admin", "org_admin"))):
    result = await db.execute(select(AIAgent).where(AIAgent.id == agent_id))
    agent = result.scalar_one_or_none()
    if not agent:
        raise HTTPException(404)
    for key, value in body.items():
        if hasattr(agent, key) and value is not None:
            setattr(agent, key, value)
    await db.commit()
    return {"status": "updated"}


@router.delete("/{agent_id}")
async def delete_agent(agent_id: str, db: AsyncSession = Depends(get_db),
                       current_user: User = Depends(require_role("super_admin", "org_admin"))):
    result = await db.execute(select(AIAgent).where(AIAgent.id == agent_id))
    agent = result.scalar_one_or_none()
    if not agent:
        raise HTTPException(404)
    await db.delete(agent)
    await db.commit()
    return {"status": "deleted"}


# ── Agent Execution ──
@router.post("/run")
async def execute_agent(body: dict, db: AsyncSession = Depends(get_db)):
    """
    Public endpoint: execute an AI agent.
    Used by chat widget when an agent is configured.

    body: { widget_key, visitor_id, message, language, visitor_email?, agent_id? }
    """
    widget_key = body.get("widget_key", "")
    message = body.get("message", "")
    language = body.get("language", "fr")

    # Find widget
    result = await db.execute(
        select(Widget).where(Widget.widget_key == widget_key, Widget.is_active == True)
    )
    widget = result.scalar_one_or_none()
    if not widget:
        raise HTTPException(404, "Widget invalide")

    org_id = widget.org_id

    # Find the right agent
    agent = None
    if body.get("agent_id"):
        result = await db.execute(select(AIAgent).where(AIAgent.id == body["agent_id"]))
        agent = result.scalar_one_or_none()

    if not agent:
        # Try to match by keywords
        result = await db.execute(
            select(AIAgent).where(
                AIAgent.org_id == org_id,
                AIAgent.is_active == True,
            ).order_by(AIAgent.priority.desc())
        )
        agents = result.scalars().all()

        msg_lower = message.lower()
        for a in agents:
            if not a.trigger_keywords:
                continue
            if any(kw.lower() in msg_lower for kw in a.trigger_keywords):
                agent = a
                break

        # Fallback to default agent
        if not agent:
            for a in agents:
                if a.is_default:
                    agent = a
                    break

        # Fallback to first active agent
        if not agent and agents:
            agent = agents[0]

    if not agent:
        raise HTTPException(404, "Aucun agent configuré")

    # Run agent
    agent_config = {
        "persona": agent.persona,
        "tools": agent.tools or ["search_knowledge_base", "transfer_to_human"],
        "auto_handoff": agent.auto_handoff,
    }

    response = await run_agent(
        user_message=message,
        agent_config=agent_config,
        conversation_history=body.get("history", []),
        org_id=org_id,
        department_id=agent.department_id or "",
        language=language,
        visitor_email=body.get("visitor_email", ""),
    )

    return {
        "agent_id": agent.id,
        "agent_name": agent.name,
        **response,
    }
