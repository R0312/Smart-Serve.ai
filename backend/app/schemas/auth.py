
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field, ConfigDict


class RegisterRequest(BaseModel):
    # Owner details
    owner_name: str = Field(min_length=2, max_length=150)
    owner_email: EmailStr
    password: str = Field(min_length=8, max_length=128)

    # Restaurant details
    restaurant_name: str = Field(min_length=2, max_length=150)
    restaurant_email: EmailStr
    phone: str = Field(min_length=10, max_length=20)
    address: str = Field(min_length=5, max_length=500)


class UserResponse(BaseModel):
    id: UUID
    name: str
    email: EmailStr
    is_active: bool

    model_config = ConfigDict(from_attributes=True)


class RegisterResponse(BaseModel):
    message: str
    user: UserResponse
    restaurant_id: UUID
    role: str


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class RefreshRequest(BaseModel):
    refresh_token: str = Field(min_length=1)


class LogoutRequest(BaseModel):
    refresh_token: str = Field(min_length=1)


class MembershipResponse(BaseModel):
    membership_id: UUID
    restaurant_id: UUID
    restaurant_name: str
    role: str
    is_restaurant_active: bool
