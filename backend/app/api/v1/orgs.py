"""Organization & Department management"""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.core.database import get_db
from app.models.models import Organization, Department, User
from app.schemas.schemas import OrgCreate, OrgOut, DeptCreate, DeptOut
from app.services.auth_deps import get_current_user, require_role

router = APIRouter(tags=["Organizations"])


@router.post("/organizations", response_model=OrgOut, status_code=201)
async def create_org(
    body: OrgCreate,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_role("super_admin")),
):
    org = Organization(name=body.name, slug=body.slug, settings=body.settings)
    db.add(org)
    await db.commit()
    await db.refresh(org)
    return org


@router.get("/organizations", response_model=list[OrgOut])
async def list_orgs(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if current_user.role.value == "super_admin":
        stmt = select(Organization)
    else:
        stmt = select(Organization).where(Organization.id == current_user.org_id)
    result = await db.execute(stmt)
    return list(result.scalars().all())


@router.post("/departments", response_model=DeptOut, status_code=201)
async def create_department(
    body: DeptCreate,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_role("super_admin", "org_admin")),
):
    dept = Department(name=body.name, org_id=body.org_id, settings=body.settings)
    db.add(dept)
    await db.commit()
    await db.refresh(dept)
    return dept


@router.get("/departments", response_model=list[DeptOut])
async def list_departments(
    org_id: str | None = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    stmt = select(Department)
    if org_id:
        stmt = stmt.where(Department.org_id == org_id)
    elif current_user.org_id:
        stmt = stmt.where(Department.org_id == current_user.org_id)
    result = await db.execute(stmt)
    return list(result.scalars().all())
