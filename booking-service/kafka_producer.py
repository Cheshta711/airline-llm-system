# booking-service/kafka_producer.py
"""
Kafka producer for the Booking Service.
Publishes events to the 'bookings' topic consumed by Notification Service.
"""

import json
import uuid
from datetime import datetime

from aiokafka import AIOKafkaProducer
from config import settings
from utils.logger import get_logger

logger = get_logger("booking-service:kafka")


class BookingProducer:
    def __init__(self):
        self._producer: AIOKafkaProducer = None

    async def start(self):
        self._producer = AIOKafkaProducer(
            bootstrap_servers=settings.KAFKA_BOOTSTRAP_SERVERS,
            value_serializer=lambda v: json.dumps(v).encode("utf-8"),
            # Retry up to 3 times on transient errors
            retries=3,
        )
        await self._producer.start()
        logger.info("Kafka producer started")

    async def stop(self):
        if self._producer:
            await self._producer.stop()

    async def _publish(self, topic: str, event_type: str, payload: dict):
        event = {
            "event_id":       str(uuid.uuid4()),
            "event_type":     event_type,
            "source_service": "booking-service",
            "payload":        payload,
            "timestamp":      datetime.utcnow().isoformat(),
        }
        try:
            await self._producer.send_and_wait(topic, event)
            logger.info(f"Published {event_type} to {topic}")
        except Exception as exc:
            # Log and continue — do not crash the booking flow
            logger.error(f"Failed to publish Kafka event {event_type}: {exc}")

    async def publish_booking_created(self, payload: dict):
        await self._publish("bookings", "booking.created", payload)

    async def publish_booking_cancelled(self, payload: dict):
        await self._publish("bookings", "booking.cancelled", payload)
