# shared/models/__init__.py
from .flight import Flight, FlightStatus
from .booking import Booking, BookingStatus
from .user import User, UserRole
from .events import KafkaEvent, EventType

__all__ = [
    "Flight", "FlightStatus",
    "Booking", "BookingStatus",
    "User", "UserRole",
    "KafkaEvent", "EventType",
]
