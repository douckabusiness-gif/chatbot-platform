"""Flow Builder API: CRUD flows + engine execution"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, delete
from app.core.database import get_db
from app.models.flow_models import Flow, FlowNode, FlowTransition
from app.models.models import User
from app.services.auth_deps import get_current_user, require_role
from app.services import flow_engine

router = APIRouter(prefix="/flows", tags=["Flows"])


# ── Flow CRUD ──
@router.post("", status_code=201)
async def create_flow(body: dict, db: AsyncSession = Depends(get_db),
                      current_user: User = Depends(require_role("super_admin", "org_admin"))):
    flow = Flow(
        org_id=current_user.org_id,
        name=body["name"],
        description=body.get("description"),
        language=body.get("language", "fr"),
        trigger_keywords=body.get("trigger_keywords", []),
        priority=body.get("priority", 0),
        widget_id=body.get("widget_id"),
    )
    db.add(flow)
    await db.commit()
    await db.refresh(flow)
    return {"id": flow.id, "name": flow.name}


@router.get("")
async def list_flows(db: AsyncSession = Depends(get_db),
                     current_user: User = Depends(get_current_user)):
    result = await db.execute(
        select(Flow).where(Flow.org_id == current_user.org_id).order_by(Flow.updated_at.desc())
    )
    flows = result.scalars().all()
    return [{"id": f.id, "name": f.name, "language": f.language, "is_active": f.is_active,
             "trigger_keywords": f.trigger_keywords, "priority": f.priority,
             "node_count": len(f.nodes), "created_at": f.created_at.isoformat()} for f in flows]


@router.get("/{flow_id}")
async def get_flow(flow_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Flow).where(Flow.id == flow_id))
    flow = result.scalar_one_or_none()
    if not flow:
        raise HTTPException(404)
    return {
        "id": flow.id, "name": flow.name, "language": flow.language,
        "trigger_keywords": flow.trigger_keywords, "is_active": flow.is_active,
        "nodes": [{"id": n.id, "type": n.type, "label": n.label, "content": n.content,
                    "config": n.config, "position": n.position} for n in flow.nodes],
        "transitions": [
            {"id": t.id, "from_node_id": t.from_node_id, "to_node_id": t.to_node_id,
             "label": t.label, "condition": t.condition}
            for n in flow.nodes for t in n.transitions
        ],
    }


@router.post("/{flow_id}/nodes", status_code=201)
async def add_node(flow_id: str, body: dict, db: AsyncSession = Depends(get_db),
                   current_user: User = Depends(require_role("super_admin", "org_admin"))):
    node = FlowNode(
        flow_id=flow_id, type=body.get("type", "message"),
        label=body.get("label"), content=body.get("content"),
        config=body.get("config", {}), position=body.get("position", {}),
    )
    db.add(node)
    await db.commit()
    await db.refresh(node)
    return {"id": node.id}


@router.post("/{flow_id}/transitions", status_code=201)
async def add_transition(flow_id: str, body: dict, db: AsyncSession = Depends(get_db),
                         current_user: User = Depends(require_role("super_admin", "org_admin"))):
    t = FlowTransition(
        flow_id=flow_id, from_node_id=body["from_node_id"],
        to_node_id=body.get("to_node_id"), label=body.get("label"),
        condition=body.get("condition"),
    )
    db.add(t)
    await db.commit()
    await db.refresh(t)
    return {"id": t.id}


@router.delete("/{flow_id}/nodes/{node_id}")
async def delete_node(flow_id: str, node_id: str, db: AsyncSession = Depends(get_db)):
    await db.execute(delete(FlowNode).where(FlowNode.id == node_id))
    await db.commit()
    return {"status": "deleted"}


# ── Flow Execution (public, used by chat) ──
@router.post("/execute")
async def execute_flow(body: dict, db: AsyncSession = Depends(get_db)):
    """Execute a flow step. Used by the chat widget when a flow is active."""
    session_flow_id = body.get("flow_id")
    session_node_id = body.get("current_node_id")

    if session_flow_id and session_node_id:
        # Continue existing flow
        return await flow_engine.continue_flow(
            db, session_flow_id, session_node_id, body.get("message", "")
        )
    elif session_flow_id:
        # Start/resume flow
        return await flow_engine.start_flow(db, session_flow_id)
    else:
        # Match flow from keywords
        org_id = body.get("org_id")
        if not org_id:
            raise HTTPException(400, "org_id required")
        flow = await flow_engine.match_flow(
            db, org_id, body.get("message", ""), body.get("language", "fr")
        )
        if not flow:
            return {"type": "none", "content": None, "node_id": None, "options": []}
        return await flow_engine.start_flow(db, flow.id)
