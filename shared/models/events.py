# shared/models/events.py
from pydantic import BaseModel, Field
from typing import Any, Dict, Optional
from datetime import datetime
from enum import Enum


class EventType(str, Enum):
    BOOKING_CREATED = "booking.created"
    BOOKING_CONFIRMED = "booking.confirmed"
    BOOKING_CANCELLED = "booking.cancelled"
    PAYMENT_PROCESSED = "payment.processed"
    NOTIFICATION_SEND = "notification.send"


class KafkaEvent(BaseModel):
    event_id: str
    event_type: EventType
    source_service: str
    payload: Dict[str, Any]
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    correlation_id: Optional[str] = None   # trace events end-to-end

    class Config:
        use_enum_values = True
