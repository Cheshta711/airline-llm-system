# shared/models/user.py
from pydantic import BaseModel, EmailStr, Field
from typing import Optional, List
from datetime import datetime
from enum import Enum


class UserRole(str, Enum):
    USER = "user"
    ADMIN = "admin"


class User(BaseModel):
    user_id: str
    name: str
    email: str
    phone: Optional[str] = None
    role: UserRole = UserRole.USER
    frequent_flyer_id: Optional[str] = None
    preferred_airlines: List[str] = []
    created_at: datetime = Field(default_factory=datetime.utcnow)

    class Config:
        use_enum_values = True
