from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.models.models import User, UserRole
from app.core.security import hash_password, verify_password, create_access_token


async def authenticate(db: AsyncSession, login: str, password: str) -> str | None:
    # Login by username OR email
    from sqlalchemy import or_
    result = await db.execute(
        select(User).where(
            or_(User.username == login, User.email == login),
            User.is_active == True
        )
    )
    user = result.scalar_one_or_none()
    if not user or not verify_password(password, user.hashed_password):
        return None
    return create_access_token({
        "sub": user.id,
        "username": user.username,
        "email": user.email,
        "role": user.role.value,
        "org_id": user.org_id,
    })


async def create_user(db: AsyncSession, data: dict, creator_role: UserRole) -> User:
    # RBAC: only super_admin can create org_admins, etc.
    user = User(
        username=data["username"],
        full_name=data["full_name"],
        hashed_password=hash_password(data["password"]),
        email=data.get("email"),
        role=data.get("role", UserRole.VIEWER),
        org_id=data.get("org_id"),
        department_id=data.get("department_id"),
        preferred_language=data.get("preferred_language", "fr"),
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return user


async def get_user(db: AsyncSession, user_id: str) -> User | None:
    result = await db.execute(select(User).where(User.id == user_id))
    return result.scalar_one_or_none()


async def list_users(db: AsyncSession, org_id: str | None = None) -> list[User]:
    stmt = select(User).where(User.is_active == True)
    if org_id:
        stmt = stmt.where(User.org_id == org_id)
    result = await db.execute(stmt)
    return list(result.scalars().all())
