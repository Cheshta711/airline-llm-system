# user-service/schemas.py
from pydantic import BaseModel, EmailStr
from typing import List, Optional


class UserRegisterRequest(BaseModel):
    name:     str
    email:    str
    password: str
    phone:    Optional[str] = None


class UserLoginRequest(BaseModel):
    email:    str
    password: str


class UserUpdateRequest(BaseModel):
    name:                Optional[str]       = None
    phone:               Optional[str]       = None
    preferred_airlines:  Optional[List[str]] = None
    frequent_flyer_id:   Optional[str]       = None


class UserResponse(BaseModel):
    user_id:             str
    name:                str
    email:               str
    phone:               Optional[str]       = None
    role:                str                 = "user"
    preferred_airlines:  List[str]           = []
    frequent_flyer_id:   Optional[str]       = None

    class Config:
        # strip hashed_password from any dict passed in
        fields = {"hashed_password": {"exclude": True}}
