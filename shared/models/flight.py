# shared/models/flight.py
from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime
from enum import Enum


class FlightStatus(str, Enum):
    SCHEDULED = "scheduled"
    DELAYED = "delayed"
    CANCELLED = "cancelled"
    COMPLETED = "completed"


class Flight(BaseModel):
    flight_id: str
    airline: str
    flight_number: str
    origin: str                  # IATA code e.g. BOM
    destination: str             # IATA code e.g. BLR
    departure_time: datetime
    arrival_time: datetime
    duration_minutes: int
    price: float
    seats_available: int
    status: FlightStatus = FlightStatus.SCHEDULED
    aircraft_type: Optional[str] = None
    stops: int = 0               # 0 = direct

    class Config:
        use_enum_values = True
