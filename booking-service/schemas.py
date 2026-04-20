# booking-service/schemas.py
from pydantic import BaseModel, Field
from typing import Optional, Dict, Any, List


class BookingCreateRequest(BaseModel):
    user_id: str
    flight_id: str
    passengers: int = Field(1, ge=1, le=9)


class FlightResponse(BaseModel):
    flight_id: str
    airline: str
    flight_number: str
    origin: str
    destination: str
    departure_time: str
    arrival_time: str
    departure_hour: int
    departure_date: str
    duration_minutes: int
    price: float
    seats_available: int
    stops: int = 0


class FlightSearchResponse(BaseModel):
    flights: List[FlightResponse]
    total: int
    origin: str
    destination: str
    date: str


class BookingResponse(BaseModel):
    booking_id: str
    user_id: str
    flight_id: str
    passengers: int
    total_price: float
    status: str
    pnr: Optional[str] = None
    flight_info: Optional[Dict[str, Any]] = None
