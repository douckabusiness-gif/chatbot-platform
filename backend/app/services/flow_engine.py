"""Flow Engine: execute conversation flows"""
import re
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_
from app.models.flow_models import Flow, FlowNode, FlowTransition


async def match_flow(db: AsyncSession, org_id: str, message: str, language: str = "fr") -> Flow | None:
    """Find the best matching flow for a message based on trigger keywords."""
    result = await db.execute(
        select(Flow)
        .where(
            Flow.org_id == org_id,
            Flow.is_active == True,
            Flow.language == language,
        )
        .order_by(Flow.priority.desc())
    )
    flows = result.scalars().all()

    msg_lower = message.lower()
    for flow in flows:
        if not flow.trigger_keywords:
            continue
        for keyword in flow.trigger_keywords:
            if keyword.lower() in msg_lower:
                return flow
    return None


async def start_flow(db: AsyncSession, flow_id: str) -> dict:
    """Start a flow: return the first node content."""
    result = await db.execute(
        select(FlowNode)
        .where(FlowNode.flow_id == flow_id)
        .order_by(FlowNode.created_at)
    )
    nodes = result.scalars().all()
    if not nodes:
        return {"type": "message", "content": "Flow vide", "node_id": None, "options": []}

    first_node = nodes[0]
    return await render_node(db, first_node)


async def continue_flow(db: AsyncSession, flow_id: str, current_node_id: str,
                        user_input: str) -> dict:
    """Continue a flow based on user input."""
    # Get transitions from current node
    result = await db.execute(
        select(FlowTransition)
        .where(FlowTransition.from_node_id == current_node_id)
    )
    transitions = result.scalars().all()

    # If no transitions, flow ends
    if not transitions:
        return {"type": "end", "content": None, "node_id": None, "options": []}

    next_node = None
    for t in transitions:
        if t.condition:
            field = t.condition.get("field")
            operator = t.condition.get("operator", "contains")
            value = t.condition.get("value", "")

            if operator == "contains" and value.lower() in user_input.lower():
                next_node = t
                break
            elif operator == "equals" and value.lower() == user_input.lower():
                next_node = t
                break
            elif operator == "regex":
                try:
                    if re.search(value, user_input, re.IGNORECASE):
                        next_node = t
                        break
                except re.error:
                    pass
        else:
            # First unconditional transition or labeled button match
            if t.label and t.label.lower() == user_input.lower():
                next_node = t
                break

    # Fallback: use first unconditional transition
    if not next_node:
        for t in transitions:
            if not t.condition:
                next_node = t
                break

    if not next_node or not next_node.to_node_id:
        return {"type": "end", "content": None, "node_id": None, "options": []}

    # Get target node
    result = await db.execute(
        select(FlowNode).where(FlowNode.id == next_node.to_node_id)
    )
    target = result.scalar_one_or_none()
    if not target:
        return {"type": "end", "content": None, "node_id": None, "options": []}

    return await render_node(db, target)


async def render_node(db: AsyncSession, node: FlowNode) -> dict:
    """Render a flow node into a chat response."""
    # Get outbound transitions for options
    result = await db.execute(
        select(FlowTransition).where(FlowTransition.from_node_id == node.id)
    )
    transitions = result.scalars().all()

    options = [
        {"label": t.label, "value": t.label}
        for t in transitions if t.label
    ]

    return {
        "type": node.type,
        "content": node.content,
        "node_id": node.id,
        "options": options,
        "config": node.config or {},
    }
