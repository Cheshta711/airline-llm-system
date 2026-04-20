# notification-service/kafka_consumer.py
"""
Async Kafka consumer.
Continuously polls the 'bookings' topic and calls `handler(event)` for each message.
"""

import json
import asyncio
from typing import Callable, Awaitable

from aiokafka import AIOKafkaConsumer
from config import settings
from utils.logger import get_logger

logger = get_logger("notification-service:kafka")


async def start_consumer(handler: Callable[[dict], Awaitable[None]]):
    """
    Connect to Kafka and consume messages from the 'bookings' topic.
    Retries every 5 seconds if Kafka is not yet available (common at startup).
    """
    while True:
        try:
            consumer = AIOKafkaConsumer(
                "bookings",
                bootstrap_servers=settings.KAFKA_BOOTSTRAP_SERVERS,
                group_id="notification-service-group",
                value_deserializer=lambda b: json.loads(b.decode("utf-8")),
                auto_offset_reset="earliest",
                enable_auto_commit=True,
            )
            await consumer.start()
            logger.info("Kafka consumer connected and listening on topic: bookings")

            async for msg in consumer:
                event = msg.value
                logger.info(f"Received event: {event.get('event_type')} offset={msg.offset}")
                try:
                    await handler(event)
                except Exception as exc:
                    # Don't let a bad event crash the consumer loop
                    logger.error(f"Error handling event: {exc}")

        except Exception as exc:
            logger.error(f"Kafka consumer error: {exc}. Retrying in 5s…")
            await asyncio.sleep(5)
