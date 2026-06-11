"""Widget management + embed scripts"""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.core.database import get_db
from app.models.models import Widget, Department, User
from app.schemas.schemas import WidgetCreate, WidgetOut
from app.services.auth_deps import get_current_user, require_role

router = APIRouter(prefix="/widgets", tags=["Widgets"])


@router.post("", response_model=WidgetOut, status_code=201)
async def create_widget(
    body: WidgetCreate,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_role("super_admin", "org_admin")),
):
    widget = Widget(**body.model_dump())
    db.add(widget)
    await db.commit()
    await db.refresh(widget)
    return widget


@router.get("", response_model=list[WidgetOut])
async def list_widgets(
    org_id: str | None = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    stmt = select(Widget)
    if org_id:
        stmt = stmt.where(Widget.org_id == org_id)
    elif current_user.org_id:
        stmt = stmt.where(Widget.org_id == current_user.org_id)
    result = await db.execute(stmt)
    return list(result.scalars().all())


@router.get("/{widget_id}", response_model=WidgetOut)
async def get_widget(widget_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Widget).where(Widget.id == widget_id))
    widget = result.scalar_one_or_none()
    if not widget:
        raise HTTPException(status_code=404, detail="Widget non trouvé")
    return widget


@router.patch("/{widget_id}", response_model=WidgetOut)
async def update_widget(
    widget_id: str,
    settings: dict,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_role("super_admin", "org_admin")),
):
    result = await db.execute(select(Widget).where(Widget.id == widget_id))
    widget = result.scalar_one_or_none()
    if not widget:
        raise HTTPException(status_code=404)
    widget.settings = {**widget.settings, **settings}
    await db.commit()
    await db.refresh(widget)
    return widget
