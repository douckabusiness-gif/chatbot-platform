"""Auth routes: login, user management"""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import get_db
from app.schemas.schemas import LoginRequest, TokenResponse, UserCreate, UserOut
from app.services import auth_service
from app.services.auth_deps import get_current_user, require_role
from app.models.models import User

router = APIRouter(prefix="/auth", tags=["Auth"])


@router.post("/login", response_model=TokenResponse)
async def login(body: LoginRequest, db: AsyncSession = Depends(get_db)):
    token = await auth_service.authenticate(db, body.login, body.password)
    if not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Identifiant ou mot de passe incorrect")
    return TokenResponse(access_token=token)


@router.post("/users", response_model=UserOut, status_code=status.HTTP_201_CREATED)
async def create_user(
    body: UserCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("super_admin", "org_admin")),
):
    user = await auth_service.create_user(db, body.model_dump(), current_user.role)
    return user


@router.get("/users/me", response_model=UserOut)
async def me(current_user: User = Depends(get_current_user)):
    return current_user


@router.get("/users", response_model=list[UserOut])
async def list_users(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("super_admin", "org_admin")),
):
    org_id = current_user.org_id if current_user.role.value != "super_admin" else None
    return await auth_service.list_users(db, org_id)
