"""Feedback API routes"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import get_db
from app.models.models import User, Widget
from app.services.auth_deps import get_current_user
from app.services import feedback_service
from sqlalchemy import select

router = APIRouter(prefix="/feedback", tags=["Feedback"])


@router.post("")
async def submit_feedback(body: dict):
    """Public endpoint: visitor submits rating. No auth required."""
    # We need a DB session — create one manually
    from app.core.database import async_session
    async with async_session() as db:
        # Lookup org from widget_key
        org_id = body.get("org_id")
        widget_key = body.get("widget_key", "")

        if not org_id and widget_key:
            result = await db.execute(select(Widget).where(Widget.widget_key == widget_key))
            w = result.scalar_one_or_none()
            if w:
                org_id = w.org_id

        if not org_id:
            raise HTTPException(400, "org_id or widget_key required")

        fb = await feedback_service.save_feedback(
            db,
            conversation_id=body.get("conversation_id"),
            widget_key=widget_key,
            org_id=org_id,
            rating=body.get("rating", "positive"),
            comment=body.get("comment"),
        )
        return {"id": fb.id, "status": "saved"}


@router.get("/stats")
async def satisfaction_stats(
    days: int = 30,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await feedback_service.get_satisfaction_stats(db, current_user.org_id, days)
