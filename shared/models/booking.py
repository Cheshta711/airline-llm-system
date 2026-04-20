# shared/models/booking.py
from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime
from enum import Enum


class BookingStatus(str, Enum):
    PENDING = "pending"
    CONFIRMED = "confirmed"
    CANCELLED = "cancelled"
    COMPLETED = "completed"


class PassengerInfo(BaseModel):
    name: str
    email: str
    phone: Optional[str] = None
    seat_preference: Optional[str] = None   # window / aisle / middle


class Booking(BaseModel):
    booking_id: str
    user_id: str
    flight_id: str
    passengers: List[PassengerInfo]
    total_price: float
    status: BookingStatus = BookingStatus.PENDING
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    pnr: Optional[str] = None              # Passenger Name Record
    payment_ref: Optional[str] = None

    class Config:
        use_enum_values = True
