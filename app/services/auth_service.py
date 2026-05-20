from sqlalchemy.ext.asyncio import AsyncSession

from app.exceptions import AppError, UnauthorizedError
from app.models import User
from app.repositories.user_repository import UserRepository
from app.schemas.auth import RegisterRequest
from app.utils.security import create_access_token, hash_password, verify_password


class AuthService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.users = UserRepository(db)

    async def register(self, data: RegisterRequest) -> User:
        email = data.email.lower()
        if await self.users.get_by_email(email):
            raise AppError("Email already registered")
        user = User(
            email=email,
            hashed_password=hash_password(data.password),
            full_name=data.full_name,
            role=data.role,
        )
        return await self.users.create(user)

    async def authenticate(self, email: str, password: str) -> str:
        user = await self.users.get_by_email(email.lower())
        if not user or not user.is_active:
            raise UnauthorizedError("Invalid credentials")
        if not verify_password(password, user.hashed_password):
            raise UnauthorizedError("Invalid credentials")
        return create_access_token(user.id, extra_claims={"role": user.role})
