# user-service/main.py
"""
User Service
Handles:
  - User registration & login (bcrypt + JWT)
  - Profile CRUD
  - MongoDB persistence
  - Redis caching for profile lookups
"""

import sys
sys.path.insert(0, "/app/shared")

from fastapi import FastAPI, HTTPException, status
from fastapi.responses import Response
from prometheus_client import Counter, generate_latest, CONTENT_TYPE_LATEST

from database import db
from schemas import (
    UserRegisterRequest, UserLoginRequest,
    UserUpdateRequest, UserResponse,
)
from auth import hash_password, verify_password, create_token
from config import settings
from utils.logger import get_logger
from utils.redis_client import cache_get, cache_set, cache_delete
from utils.id_generator import generate_id

logger = get_logger("user-service")

app = FastAPI(title="User Service", version="1.0.0")

USERS_REGISTERED = Counter("users_registered_total", "Total users registered")
LOGINS           = Counter("user_logins_total", "Total login attempts", ["result"])


@app.on_event("startup")
async def startup():
    await db.connect()
    logger.info("User Service started")


@app.get("/health")
async def health():
    return {"status": "ok", "service": "user-service"}


@app.get("/metrics")
async def metrics():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


# ═══════════════════════════════════════════════════════════════════════════════
# AUTH
# ═══════════════════════════════════════════════════════════════════════════════

@app.post("/users/register", response_model=UserResponse, status_code=201)
async def register(req: UserRegisterRequest):
    # Check duplicate email
    existing = await db.users.find_one({"email": req.email})
    if existing:
        raise HTTPException(status_code=409, detail="Email already registered")

    user_id = generate_id("USR")
    user_doc = {
        "user_id":           user_id,
        "name":              req.name,
        "email":             req.email,
        "phone":             req.phone,
        "hashed_password":   hash_password(req.password),
        "role":              "user",
        "preferred_airlines": [],
        "frequent_flyer_id": None,
    }
    await db.users.insert_one(user_doc)
    USERS_REGISTERED.inc()
    logger.info(f"New user registered: {user_id}")
    return UserResponse(**user_doc)


@app.post("/users/login")
async def login(req: UserLoginRequest):
    user = await db.users.find_one({"email": req.email})
    if not user or not verify_password(req.password, user["hashed_password"]):
        LOGINS.labels(result="failure").inc()
        raise HTTPException(status_code=401, detail="Invalid email or password")

    LOGINS.labels(result="success").inc()
    token = create_token({"user_id": user["user_id"], "email": user["email"]})
    return {
        "access_token": token,
        "token_type":   "bearer",
        "user_id":      user["user_id"],
        "email":        user["email"],
        "name":         user["name"],
    }


# ═══════════════════════════════════════════════════════════════════════════════
# PROFILE CRUD
# ═══════════════════════════════════════════════════════════════════════════════

@app.get("/users/{user_id}", response_model=UserResponse)
async def get_user(user_id: str):
    # Try Redis cache first
    cache_key = f"user:{user_id}"
    cached = await cache_get(cache_key)
    if cached:
        return UserResponse(**cached)

    user = await db.users.find_one({"user_id": user_id})
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    # Cache for 5 minutes
    await cache_set(cache_key, {k: v for k, v in user.items() if k != "hashed_password"}, ttl_seconds=300)
    return UserResponse(**user)


@app.put("/users/{user_id}", response_model=UserResponse)
async def update_user(user_id: str, req: UserUpdateRequest):
    user = await db.users.find_one({"user_id": user_id})
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    update_data = req.dict(exclude_none=True)
    await db.users.update_one({"user_id": user_id}, {"$set": update_data})

    # Bust cache
    await cache_delete(f"user:{user_id}")

    updated = await db.users.find_one({"user_id": user_id})
    return UserResponse(**updated)


@app.delete("/users/{user_id}", status_code=204)
async def delete_user(user_id: str):
    result = await db.users.delete_one({"user_id": user_id})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="User not found")
    await cache_delete(f"user:{user_id}")
