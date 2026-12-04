
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.session import get_db
from app.schemas.auth import (
    RegisterRequest,
    RegisterResponse,
    LoginRequest,
    TokenResponse,
    RefreshRequest,
    LogoutRequest,
    MembershipResponse,
    UserResponse,
)
from app.services.auth_service import AuthService
from app.core.dependencies import get_current_user
from app.models.user import User


router = APIRouter(
    prefix="/api/v1/auth",
    tags=["Authentication"]
)


@router.post("/register", response_model=RegisterResponse, status_code=201)
async def register(
    registration_data: RegisterRequest,
    db: AsyncSession = Depends(get_db),
):
    return await AuthService.register(db, registration_data)


@router.post("/login", response_model=TokenResponse)
async def login(
    login_data: LoginRequest,
    db: AsyncSession = Depends(get_db),
):
    return await AuthService.login(
        db,
        email=str(login_data.email),
        password=login_data.password,
    )


@router.post("/refresh", response_model=TokenResponse)
async def refresh_access_token(
    refresh_data: RefreshRequest,
    db: AsyncSession = Depends(get_db),
):
    return await AuthService.refresh_access_token(
        db,
        refresh_data.refresh_token,
    )


@router.get("/me", response_model=UserResponse)
async def get_me(
    current_user: User = Depends(get_current_user),
):
    return current_user


@router.post("/logout")
async def logout(
    logout_data: LogoutRequest,
    db: AsyncSession = Depends(get_db),
):
    return await AuthService.logout(db, logout_data.refresh_token)


@router.get("/memberships", response_model=list[MembershipResponse])
async def get_my_memberships(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await AuthService.get_user_memberships(db, current_user.id)
