# recommendation-service/main.py
"""
Recommendation Service
Generates personalised flight recommendations based on:
  - User booking history
  - Popular routes
  - Price trends
Results are cached in Redis for 10 minutes.
"""

import sys
sys.path.insert(0, "/app/shared")

import httpx
from fastapi import FastAPI, HTTPException
from fastapi.responses import Response
from prometheus_client import Counter, generate_latest, CONTENT_TYPE_LATEST

from config import settings
from utils.logger import get_logger
from utils.redis_client import cache_get, cache_set

logger = get_logger("recommendation-service")

app = FastAPI(title="Recommendation Service", version="1.0.0")

REC_SERVED = Counter("recommendations_served_total", "Total recommendation responses served")


@app.get("/health")
async def health():
    return {"status": "ok", "service": "recommendation-service"}


@app.get("/metrics")
async def metrics():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.get("/recommendations/{user_id}")
async def get_recommendations(user_id: str):
    """
    Return personalised flight recommendations for a user.

    Strategy:
      1. Check Redis cache (10-min TTL)
      2. Fetch user's past bookings from Booking Service
      3. Derive preferred routes from history
      4. Fetch current cheap flights on those routes
      5. Augment with trending popular routes
    """
    cache_key = f"recommendations:{user_id}"
    cached = await cache_get(cache_key)
    if cached:
        logger.info(f"Rec cache HIT for user={user_id}")
        return cached

    async with httpx.AsyncClient(timeout=10.0) as client:
        # Fetch booking history
        try:
            history_resp = await client.get(
                f"{settings.BOOKING_SERVICE_URL}/bookings/user/{user_id}"
            )
            history = history_resp.json().get("bookings", [])
        except Exception:
            history = []

        # Extract frequently travelled routes
        route_counts: dict = {}
        for b in history:
            info = b.get("flight_info", {})
            route = (info.get("origin", ""), info.get("destination", ""))
            if route[0] and route[1]:
                route_counts[route] = route_counts.get(route, 0) + 1

        # Sort by frequency; fall back to popular defaults
        preferred_routes = sorted(route_counts, key=route_counts.get, reverse=True)[:3]
        if not preferred_routes:
            preferred_routes = [("BOM", "DEL"), ("BLR", "BOM"), ("DEL", "BLR")]

        # Fetch cheap flights on preferred routes (next 3 days)
        from datetime import date, timedelta
        tomorrow = (date.today() + timedelta(days=1)).isoformat()

        recommendations = []
        for origin, destination in preferred_routes:
            try:
                resp = await client.get(
                    f"{settings.BOOKING_SERVICE_URL}/flights/search",
                    params={
                        "origin": origin,
                        "destination": destination,
                        "date": tomorrow,
                        "sort_by": "price",
                    },
                )
                flights = resp.json().get("flights", [])[:2]   # top 2 per route
                for f in flights:
                    f["recommendation_reason"] = (
                        "Based on your travel history"
                        if (origin, destination) in route_counts
                        else "Popular route"
                    )
                recommendations.extend(flights)
            except Exception as exc:
                logger.warning(f"Failed to fetch flights for {origin}→{destination}: {exc}")

    result = {
        "user_id": user_id,
        "recommendations": recommendations[:8],   # cap at 8 cards
        "based_on": "booking_history",
    }

    await cache_set(cache_key, result, ttl_seconds=600)
    REC_SERVED.inc()
    return result


@app.get("/recommendations/popular/routes")
async def popular_routes():
    """Return globally trending routes (static for demo; wire to analytics in prod)."""
    return {
        "popular_routes": [
            {"origin": "BOM", "destination": "DEL", "trend": "↑ 18%"},
            {"origin": "BLR", "destination": "BOM", "trend": "↑ 12%"},
            {"origin": "DEL", "destination": "BLR", "trend": "↑  9%"},
            {"origin": "HYD", "destination": "BOM", "trend": "↑  7%"},
        ]
    }
