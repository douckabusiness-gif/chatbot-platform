"""Queue API routes"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import get_db
from app.models.models import User
from app.services.auth_deps import get_current_user, require_role
from app.services import queue_service

router = APIRouter(prefix="/queue", tags=["Queue"])


@router.get("/stats")
async def queue_stats(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await queue_service.get_queue_stats(db, current_user.org_id)


@router.post("/auto-assign")
async def auto_assign(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("super_admin", "org_admin")),
):
    assigned = await queue_service.auto_assign_queue(db, current_user.org_id)
    return {"assigned": len(assigned), "details": assigned}
