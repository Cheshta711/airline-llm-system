# booking-service/main.py
"""
Booking Service
Handles:
  - Flight inventory search (with Redis caching)
  - Booking creation / cancellation
  - Publishes Kafka events on booking lifecycle changes
  - Prometheus metrics
"""

import sys
sys.path.insert(0, "/app/shared")

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import Response
from prometheus_client import Counter, Histogram, generate_latest, CONTENT_TYPE_LATEST
import asyncio

from database import db
from kafka_producer import BookingProducer
from schemas import (
    BookingCreateRequest, BookingResponse,
    FlightSearchResponse, FlightResponse,
)
from flight_seeder import seed_flights
from config import settings
from utils.logger import get_logger
from utils.redis_client import cache_get, cache_set
from utils.id_generator import generate_id, generate_pnr

logger = get_logger("booking-service")

app = FastAPI(title="Booking Service", version="1.0.0")

producer = BookingProducer()

# ─── Metrics ──────────────────────────────────────────────────────────────────
BOOKINGS_CREATED  = Counter("bookings_created_total",  "Total bookings created")
BOOKINGS_CANCELLED = Counter("bookings_cancelled_total", "Total bookings cancelled")
SEARCH_LATENCY    = Histogram("flight_search_latency_seconds", "Flight search latency")


@app.on_event("startup")
async def startup():
    await db.connect()
    await seed_flights(db)          # load sample flight data into MongoDB
    await producer.start()
    logger.info("Booking Service started")


@app.on_event("shutdown")
async def shutdown():
    await producer.stop()


@app.get("/health")
async def health():
    return {"status": "ok", "service": "booking-service"}


@app.get("/metrics")
async def metrics():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


# ═══════════════════════════════════════════════════════════════════════════════
# FLIGHTS
# ═══════════════════════════════════════════════════════════════════════════════

@app.get("/flights/search", response_model=FlightSearchResponse)
async def search_flights(
    origin: str,
    destination: str,
    date: str,
    passengers: int = 1,
    sort_by: str = "price",
    time_preference: str = None,
):
    """
    Search available flights with Redis caching (5-minute TTL).
    """
    cache_key = f"flights:{origin}:{destination}:{date}:{sort_by}:{time_preference}"

    with SEARCH_LATENCY.time():
        # 1. Try cache first
        cached = await cache_get(cache_key)
        if cached:
            logger.info(f"Cache HIT for {cache_key}")
            return FlightSearchResponse(**cached)

        # 2. Query MongoDB
        query: dict = {
            "origin": origin.upper(),
            "destination": destination.upper(),
            "seats_available": {"$gte": passengers},
        }

        # Filter by date prefix (stored as ISO string)
        if date:
            query["departure_date"] = date

        # Time-of-day filter
        time_ranges = {
            "morning":   (0, 12),
            "afternoon": (12, 17),
            "evening":   (17, 21),
            "night":     (21, 24),
        }
        if time_preference and time_preference.lower() in time_ranges:
            start_h, end_h = time_ranges[time_preference.lower()]
            query["departure_hour"] = {"$gte": start_h, "$lt": end_h}

        # Sort field mapping
        sort_map = {"price": "price", "duration": "duration_minutes", "departure": "departure_hour"}
        sort_field = sort_map.get(sort_by, "price")

        flights_raw = await db.flights.find(query).sort(sort_field, 1).to_list(length=20)

        flights = [FlightResponse(**f) for f in flights_raw]
        result = FlightSearchResponse(
            flights=flights,
            total=len(flights),
            origin=origin.upper(),
            destination=destination.upper(),
            date=date,
        )

        # 3. Store in cache
        await cache_set(cache_key, result.dict(), ttl_seconds=300)

    return result


@app.get("/flights/{flight_id}", response_model=FlightResponse)
async def get_flight(flight_id: str):
    flight = await db.flights.find_one({"flight_id": flight_id})
    if not flight:
        raise HTTPException(status_code=404, detail="Flight not found")
    return FlightResponse(**flight)


# ═══════════════════════════════════════════════════════════════════════════════
# BOOKINGS
# ═══════════════════════════════════════════════════════════════════════════════

@app.post("/bookings", response_model=BookingResponse, status_code=201)
async def create_booking(req: BookingCreateRequest):
    """
    Create a booking:
      1. Validate flight exists and has seats
      2. Decrement seat count atomically
      3. Persist booking document
      4. Publish booking.created Kafka event
    """
    # Fetch flight
    flight = await db.flights.find_one({"flight_id": req.flight_id})
    if not flight:
        raise HTTPException(status_code=404, detail="Flight not found")

    if flight["seats_available"] < req.passengers:
        raise HTTPException(
            status_code=409,
            detail=f"Only {flight['seats_available']} seats available",
        )

    # Build booking document
    booking_id = generate_id("BK")
    pnr        = generate_pnr()
    total_price = flight["price"] * req.passengers

    booking_doc = {
        "booking_id":  booking_id,
        "user_id":     req.user_id,
        "flight_id":   req.flight_id,
        "passengers":  req.passengers,
        "total_price": total_price,
        "status":      "confirmed",
        "pnr":         pnr,
        "flight_info": {
            "airline":        flight["airline"],
            "flight_number":  flight["flight_number"],
            "origin":         flight["origin"],
            "destination":    flight["destination"],
            "departure_time": flight["departure_time"],
            "arrival_time":   flight["arrival_time"],
        },
    }

    # Persist to MongoDB
    await db.bookings.insert_one(booking_doc)

    # Decrement seats
    await db.flights.update_one(
        {"flight_id": req.flight_id},
        {"$inc": {"seats_available": -req.passengers}},
    )

    # Publish Kafka event
    await producer.publish_booking_created({
        "booking_id": booking_id,
        "user_id":    req.user_id,
        "flight_id":  req.flight_id,
        "pnr":        pnr,
        "total_price": total_price,
        "flight_info": booking_doc["flight_info"],
    })

    BOOKINGS_CREATED.inc()
    logger.info(f"Booking created: {booking_id} PNR={pnr}")
    return BookingResponse(**booking_doc)


@app.get("/bookings/{booking_id}", response_model=BookingResponse)
async def get_booking(booking_id: str):
    booking = await db.bookings.find_one({"booking_id": booking_id})
    if not booking:
        raise HTTPException(status_code=404, detail="Booking not found")
    return BookingResponse(**booking)


@app.get("/bookings/user/{user_id}")
async def get_user_bookings(user_id: str):
    bookings = await db.bookings.find({"user_id": user_id}).to_list(length=50)
    return {"bookings": [BookingResponse(**b).dict() for b in bookings]}


@app.delete("/bookings/{booking_id}", response_model=BookingResponse)
async def cancel_booking(booking_id: str):
    booking = await db.bookings.find_one({"booking_id": booking_id})
    if not booking:
        raise HTTPException(status_code=404, detail="Booking not found")

    if booking["status"] == "cancelled":
        raise HTTPException(status_code=409, detail="Booking already cancelled")

    # Update status
    await db.bookings.update_one(
        {"booking_id": booking_id},
        {"$set": {"status": "cancelled"}},
    )

    # Return seat to inventory
    await db.flights.update_one(
        {"flight_id": booking["flight_id"]},
        {"$inc": {"seats_available": booking["passengers"]}},
    )

    # Publish Kafka event
    await producer.publish_booking_cancelled({
        "booking_id": booking_id,
        "user_id":    booking["user_id"],
        "pnr":        booking["pnr"],
    })

    BOOKINGS_CANCELLED.inc()
    booking["status"] = "cancelled"
    return BookingResponse(**booking)
