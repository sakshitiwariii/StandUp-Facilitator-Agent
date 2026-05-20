from pydantic import EmailStr, Field

from app.schemas.common import ORMModel, Timestamped


class UserBase(ORMModel):
    email: EmailStr
    full_name: str
    role: str
    phone_e164: str | None = None
    is_active: bool = True


class UserCreate(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=1, max_length=255)
    role: str = Field(default="employee", pattern="^(manager|employee)$")
    phone_e164: str | None = Field(default=None, max_length=32)


class UserUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=1, max_length=255)
    phone_e164: str | None = Field(default=None, max_length=32)
    password: str | None = Field(default=None, min_length=8, max_length=128)


class UserRead(UserBase, Timestamped):
    id: int
