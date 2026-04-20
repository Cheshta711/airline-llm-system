# api-gateway/main.py
"""
API Gateway – single entry point for all client requests.

Responsibilities:
  - JWT authentication
  - Rate limiting (Redis)
  - Request routing to downstream microservices
  - Prometheus metrics
  - Request/response logging
"""

import os
import time
import httpx
from fastapi import FastAPI, Request, HTTPException, Depends, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from prometheus_client import Counter, Histogram, generate_latest, CONTENT_TYPE_LATEST
from starlette.responses import Response

from auth import verify_token, create_token
from config import settings

import sys
sys.path.insert(0, "/app/shared")
from utils.logger import get_logger
from utils.redis_client import rate_limit_check

logger = get_logger("api-gateway")

app = FastAPI(
    title="Airline LLM System – API Gateway",
    version="1.0.0",
    description="Unified entry point for the airline booking microservices",
)

# ─── CORS ────────────────────────────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],   # tighten in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ─── Prometheus metrics ───────────────────────────────────────────────────────
REQUEST_COUNT = Counter(
    "gateway_requests_total",
    "Total requests received by the API Gateway",
    ["method", "endpoint", "status_code"],
)
REQUEST_LATENCY = Histogram(
    "gateway_request_latency_seconds",
    "Request latency in seconds",
    ["endpoint"],
)


# ─── Middleware: logging + metrics ────────────────────────────────────────────
@app.middleware("http")
async def metrics_middleware(request: Request, call_next):
    start = time.time()
    response = await call_next(request)
    latency = time.time() - start
    REQUEST_COUNT.labels(
        method=request.method,
        endpoint=request.url.path,
        status_code=response.status_code,
    ).inc()
    REQUEST_LATENCY.labels(endpoint=request.url.path).observe(latency)
    logger.info(
        f"{request.method} {request.url.path} → {response.status_code} "
        f"({latency:.3f}s)"
    )
    return response


# ─── Helper: proxy a request to a downstream service ─────────────────────────
async def proxy(
    method: str,
    url: str,
    *,
    json_body=None,
    params=None,
    headers=None,
) -> dict:
    """Forward a request to a microservice and return its JSON response."""
    async with httpx.AsyncClient(timeout=30.0) as client:
        resp = await client.request(
            method,
            url,
            json=json_body,
            params=params,
            headers=headers or {},
        )
    if resp.status_code >= 400:
        raise HTTPException(status_code=resp.status_code, detail=resp.text)
    return resp.json()


# ─── Rate-limit dependency ────────────────────────────────────────────────────
async def rate_limit(request: Request):
    client_ip = request.client.host
    key = f"rate_limit:{client_ip}"
    allowed = await rate_limit_check(key, limit=60, window=60)
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Rate limit exceeded. Max 60 requests/minute.",
        )


# ─── Auth dependency ──────────────────────────────────────────────────────────
async def auth_required(request: Request):
    token = request.headers.get("Authorization", "").replace("Bearer ", "")
    if not token:
        raise HTTPException(status_code=401, detail="Missing auth token")
    payload = verify_token(token)
    if not payload:
        raise HTTPException(status_code=401, detail="Invalid or expired token")
    request.state.user = payload
    return payload


# ═══════════════════════════════════════════════════════════════════════════════
# ROUTES
# ═══════════════════════════════════════════════════════════════════════════════

@app.get("/health")
async def health():
    return {"status": "ok", "service": "api-gateway"}


@app.get("/metrics")
async def metrics():
    """Prometheus scrape endpoint."""
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


# ── Auth ──────────────────────────────────────────────────────────────────────
@app.post("/auth/login")
async def login(payload: dict):
    """Proxy login request to User Service and return a JWT."""
    data = await proxy(
        "POST",
        f"{settings.USER_SERVICE_URL}/users/login",
        json_body=payload,
    )
    token = create_token({"user_id": data["user_id"], "email": data["email"]})
    return {"access_token": token, "token_type": "bearer", **data}


@app.post("/auth/register")
async def register(payload: dict):
    return await proxy("POST", f"{settings.USER_SERVICE_URL}/users/register", json_body=payload)


# ── LLM / natural-language query ─────────────────────────────────────────────
@app.post("/query", dependencies=[Depends(rate_limit), Depends(auth_required)])
async def natural_language_query(request: Request, payload: dict):
    """
    Main endpoint for natural language queries.
    Forwards to LLM Service which parses intent and orchestrates downstream calls.
    """
    user = request.state.user
    return await proxy(
        "POST",
        f"{settings.LLM_SERVICE_URL}/llm/query",
        json_body={"query": payload.get("query"), "user_id": user["user_id"]},
    )


# ── Flights ───────────────────────────────────────────────────────────────────
@app.get("/flights/search", dependencies=[Depends(rate_limit)])
async def search_flights(
    origin: str,
    destination: str,
    date: str,
    passengers: int = 1,
    sort_by: str = "price",
):
    return await proxy(
        "GET",
        f"{settings.BOOKING_SERVICE_URL}/flights/search",
        params=dict(
            origin=origin,
            destination=destination,
            date=date,
            passengers=passengers,
            sort_by=sort_by,
        ),
    )


@app.get("/flights/{flight_id}", dependencies=[Depends(rate_limit)])
async def get_flight(flight_id: str):
    return await proxy("GET", f"{settings.BOOKING_SERVICE_URL}/flights/{flight_id}")


# ── Bookings ─────────────────────────────────────────────────────────────────
@app.post("/bookings", dependencies=[Depends(rate_limit), Depends(auth_required)])
async def create_booking(request: Request, payload: dict):
    user = request.state.user
    payload["user_id"] = user["user_id"]
    return await proxy("POST", f"{settings.BOOKING_SERVICE_URL}/bookings", json_body=payload)


@app.get("/bookings/{booking_id}", dependencies=[Depends(rate_limit), Depends(auth_required)])
async def get_booking(booking_id: str):
    return await proxy("GET", f"{settings.BOOKING_SERVICE_URL}/bookings/{booking_id}")


@app.delete("/bookings/{booking_id}", dependencies=[Depends(rate_limit), Depends(auth_required)])
async def cancel_booking(booking_id: str):
    return await proxy("DELETE", f"{settings.BOOKING_SERVICE_URL}/bookings/{booking_id}")


# ── Recommendations ───────────────────────────────────────────────────────────
@app.get("/recommendations", dependencies=[Depends(rate_limit), Depends(auth_required)])
async def get_recommendations(request: Request):
    user = request.state.user
    return await proxy(
        "GET",
        f"{settings.RECOMMENDATION_SERVICE_URL}/recommendations/{user['user_id']}",
    )


# ── Users ─────────────────────────────────────────────────────────────────────
@app.get("/users/me", dependencies=[Depends(auth_required)])
async def get_profile(request: Request):
    user = request.state.user
    return await proxy("GET", f"{settings.USER_SERVICE_URL}/users/{user['user_id']}")


@app.put("/users/me", dependencies=[Depends(auth_required)])
async def update_profile(request: Request, payload: dict):
    user = request.state.user
    return await proxy(
        "PUT",
        f"{settings.USER_SERVICE_URL}/users/{user['user_id']}",
        json_body=payload,
    )
