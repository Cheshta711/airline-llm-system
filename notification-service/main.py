# notification-service/main.py
"""
Notification Service
  - Consumes Kafka events from the 'bookings' topic
  - Sends email / SMS notifications (simulated via logging in dev)
  - Exposes HTTP endpoints for manual notification triggers
  - Persists notification log to MongoDB
"""

import sys
sys.path.insert(0, "/app/shared")

import asyncio
import json
import uuid
from datetime import datetime

from fastapi import FastAPI
from fastapi.responses import Response
from prometheus_client import Counter, generate_latest, CONTENT_TYPE_LATEST

from kafka_consumer import start_consumer
from notifier import send_email_notification, send_sms_notification
from database import db
from config import settings
from utils.logger import get_logger

logger = get_logger("notification-service")

app = FastAPI(title="Notification Service", version="1.0.0")

NOTIFICATIONS_SENT = Counter(
    "notifications_sent_total", "Total notifications dispatched", ["channel", "event_type"]
)


@app.on_event("startup")
async def startup():
    await db.connect()
    # Start the Kafka consumer loop as a background task
    asyncio.create_task(start_consumer(handle_event))
    logger.info("Notification Service started; Kafka consumer running in background")


@app.get("/health")
async def health():
    return {"status": "ok", "service": "notification-service"}


@app.get("/metrics")
async def metrics():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.get("/notifications/{user_id}")
async def get_user_notifications(user_id: str):
    """Retrieve notification history for a user."""
    notes = await db.notifications.find(
        {"user_id": user_id}
    ).sort("sent_at", -1).to_list(length=20)
    return {"notifications": notes}


# ─── Event handler (called by Kafka consumer) ─────────────────────────────────
async def handle_event(event: dict):
    """Route an incoming Kafka event to the appropriate notification handlers."""
    event_type = event.get("event_type")
    payload    = event.get("payload", {})
    user_id    = payload.get("user_id")

    logger.info(f"Handling event: {event_type} for user={user_id}")

    if event_type == "booking.created":
        subject = f"✈ Booking Confirmed – PNR {payload.get('pnr')}"
        body = (
            f"Your booking is confirmed!\n\n"
            f"PNR:         {payload.get('pnr')}\n"
            f"Flight:      {payload.get('flight_info', {}).get('flight_number', 'N/A')}\n"
            f"From:        {payload.get('flight_info', {}).get('origin', '')}\n"
            f"To:          {payload.get('flight_info', {}).get('destination', '')}\n"
            f"Departure:   {payload.get('flight_info', {}).get('departure_time', '')}\n"
            f"Total Paid:  ₹{payload.get('total_price', 0)}\n\n"
            f"Have a great flight!"
        )
        await _dispatch(user_id, event_type, subject, body, payload)

    elif event_type == "booking.cancelled":
        subject = f"Booking Cancelled – PNR {payload.get('pnr')}"
        body = (
            f"Your booking (PNR: {payload.get('pnr')}) has been cancelled.\n"
            f"Refund will be processed in 5–7 business days."
        )
        await _dispatch(user_id, event_type, subject, body, payload)

    else:
        logger.warning(f"Unhandled event type: {event_type}")


async def _dispatch(user_id: str, event_type: str, subject: str, body: str, payload: dict):
    """Send via all channels and log to MongoDB."""
    await send_email_notification(user_id, subject, body)
    await send_sms_notification(user_id, body[:160])   # SMS length cap

    # Persist notification record
    await db.notifications.insert_one({
        "notification_id": str(uuid.uuid4()),
        "user_id":         user_id,
        "event_type":      event_type,
        "subject":         subject,
        "body":            body,
        "channels":        ["email", "sms"],
        "sent_at":         datetime.utcnow().isoformat(),
        "payload":         payload,
    })

    NOTIFICATIONS_SENT.labels(channel="email", event_type=event_type).inc()
    NOTIFICATIONS_SENT.labels(channel="sms",   event_type=event_type).inc()
