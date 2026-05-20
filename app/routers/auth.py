from typing import Annotated

from fastapi import APIRouter, Depends
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.schemas.auth import LoginRequest, RegisterRequest, Token
from app.schemas.user import UserRead
from app.services.auth_service import AuthService

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=UserRead)
async def register(data: RegisterRequest, db: Annotated[AsyncSession, Depends(get_db)]) -> UserRead:
    svc = AuthService(db)
    user = await svc.register(data)
    return UserRead.model_validate(user)


@router.post("/token", response_model=Token)
async def login_token(
    form_data: Annotated[OAuth2PasswordRequestForm, Depends()],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> Token:
    svc = AuthService(db)
    token = await svc.authenticate(form_data.username, form_data.password)
    return Token(access_token=token)


@router.post("/login", response_model=Token)
async def login_json(data: LoginRequest, db: Annotated[AsyncSession, Depends(get_db)]) -> Token:
    svc = AuthService(db)
    token = await svc.authenticate(data.email, data.password)
    return Token(access_token=token)
