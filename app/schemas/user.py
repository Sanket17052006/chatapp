from pydantic import BaseModel, EmailStr
from datetime import datetime


class UserRegister(BaseModel):
    """
    Shape of the request body for POST /auth/register.

    EmailStr validates that the string is a valid email format.
    """
    email: EmailStr
    password: str


class UserLogin(BaseModel):
    """Shape of the request body for POST /auth/login."""
    email: EmailStr
    password: str


class UserResponse(BaseModel):
    id: int
    email: str
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class TokenData(BaseModel):
    email: str | None = None