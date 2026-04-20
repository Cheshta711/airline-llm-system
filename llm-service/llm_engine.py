# llm-service/llm_engine.py
"""
LLMEngine – wraps LangChain chains to:
  1. Classify intent
  2. Extract structured parameters
  3. Call the appropriate microservice(s)
  4. Return a structured response

Supports intents:
  - SEARCH_FLIGHTS
  - BOOK_FLIGHT
  - CANCEL_BOOKING
  - GET_RECOMMENDATIONS
  - GET_BOOKING_STATUS
  - GENERAL_INFO
"""

import json
import os
from typing import Any, Dict, Optional

import httpx
from langchain_openai import ChatOpenAI
from langchain.prompts import ChatPromptTemplate
from langchain.output_parsers import PydanticOutputParser
from pydantic import BaseModel, Field
from typing import List

from config import settings


# ─── Pydantic model for structured LLM output ────────────────────────────────
class ParsedIntent(BaseModel):
    intent: str = Field(
        description=(
            "One of: SEARCH_FLIGHTS, BOOK_FLIGHT, CANCEL_BOOKING, "
            "GET_RECOMMENDATIONS, GET_BOOKING_STATUS, GENERAL_INFO"
        )
    )
    origin: Optional[str] = Field(None, description="IATA city/airport code e.g. BOM")
    destination: Optional[str] = Field(None, description="IATA city/airport code e.g. BLR")
    date: Optional[str] = Field(None, description="Travel date in YYYY-MM-DD format")
    time_preference: Optional[str] = Field(None, description="morning / afternoon / evening / night")
    passengers: int = Field(1, description="Number of passengers")
    sort_by: str = Field("price", description="price / duration / departure")
    booking_id: Optional[str] = Field(None, description="Existing booking reference if relevant")
    flight_id: Optional[str] = Field(None, description="Specific flight ID if mentioned")
    confidence: float = Field(1.0, description="Confidence score 0-1")
    clarification_needed: bool = Field(False, description="True if query is ambiguous")
    clarification_message: Optional[str] = Field(None, description="What to ask the user")


# ─── IATA city-name → code mapping (simplified) ──────────────────────────────
CITY_TO_IATA = {
    "mumbai": "BOM", "bombay": "BOM",
    "delhi": "DEL", "new delhi": "DEL",
    "bangalore": "BLR", "bengaluru": "BLR",
    "chennai": "MAA", "madras": "MAA",
    "hyderabad": "HYD",
    "kolkata": "CCU", "calcutta": "CCU",
    "goa": "GOI",
    "pune": "PNQ",
    "ahmedabad": "AMD",
    "jaipur": "JAI",
    "kochi": "COK",
}


def normalize_city(name: Optional[str]) -> Optional[str]:
    """Convert city name to IATA code if needed."""
    if not name:
        return None
    lower = name.lower().strip()
    return CITY_TO_IATA.get(lower, name.upper())


# ─── Prompt template ─────────────────────────────────────────────────────────
SYSTEM_PROMPT = """You are an AI assistant for an airline booking system.
Parse the user's natural-language query and extract structured information.

Today's date is {today}.

Rules:
- Convert city names to IATA codes (e.g. Mumbai → BOM, Bangalore → BLR, Delhi → DEL).
- If the user says "tomorrow", calculate the actual date.
- If the user says "evening", set time_preference to "evening".
- If origin or destination is missing, set clarification_needed to true.
- sort_by defaults to "price" for queries containing "cheapest" or "cheap".
- sort_by = "duration" for "fastest", "quickest".
- sort_by = "departure" for specific time requests.

{format_instructions}
"""

USER_PROMPT = "User query: {query}"


class LLMEngine:
    def __init__(self):
        self.llm = ChatOpenAI(
            model="gpt-4o-mini",
            temperature=0,
            openai_api_key=settings.OPENAI_API_KEY,
        )
        self.parser = PydanticOutputParser(pydantic_object=ParsedIntent)
        self.prompt = ChatPromptTemplate.from_messages([
            ("system", SYSTEM_PROMPT),
            ("human", USER_PROMPT),
        ])
        self.chain = self.prompt | self.llm | self.parser

    async def process(self, query: str, user_id: str) -> Dict[str, Any]:
        """Main entry point: parse the query and call the right service."""
        from datetime import date
        today = date.today().isoformat()

        # 1. Parse intent via LLM
        parsed: ParsedIntent = await self.chain.ainvoke({
            "query": query,
            "today": today,
            "format_instructions": self.parser.get_format_instructions(),
        })

        # Normalize city codes
        parsed.origin = normalize_city(parsed.origin)
        parsed.destination = normalize_city(parsed.destination)

        # 2. If the LLM needs clarification, return early
        if parsed.clarification_needed:
            return {
                "intent": parsed.intent,
                "status": "clarification_needed",
                "message": parsed.clarification_message or "Could you provide more details?",
                "parsed": parsed.dict(),
                "data": None,
            }

        # 3. Route to the correct microservice
        data = await self._route(parsed, user_id)

        return {
            "intent": parsed.intent,
            "status": "success",
            "message": self._build_message(parsed, data),
            "parsed": parsed.dict(),
            "data": data,
        }

    async def _route(self, parsed: ParsedIntent, user_id: str) -> Any:
        """Call the appropriate downstream microservice based on intent."""
        intent = parsed.intent

        if intent == "SEARCH_FLIGHTS":
            return await self._search_flights(parsed)

        elif intent == "BOOK_FLIGHT":
            return await self._book_flight(parsed, user_id)

        elif intent == "CANCEL_BOOKING":
            return await self._cancel_booking(parsed)

        elif intent == "GET_RECOMMENDATIONS":
            return await self._get_recommendations(user_id)

        elif intent == "GET_BOOKING_STATUS":
            return await self._get_booking_status(parsed)

        else:
            return {"message": "I can help you search flights, book, or manage bookings."}

    async def _search_flights(self, parsed: ParsedIntent) -> Any:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.get(
                f"{settings.BOOKING_SERVICE_URL}/flights/search",
                params={
                    "origin": parsed.origin,
                    "destination": parsed.destination,
                    "date": parsed.date,
                    "passengers": parsed.passengers,
                    "sort_by": parsed.sort_by,
                    "time_preference": parsed.time_preference,
                },
            )
            resp.raise_for_status()
            return resp.json()

    async def _book_flight(self, parsed: ParsedIntent, user_id: str) -> Any:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(
                f"{settings.BOOKING_SERVICE_URL}/bookings",
                json={
                    "user_id": user_id,
                    "flight_id": parsed.flight_id,
                    "passengers": parsed.passengers,
                },
            )
            resp.raise_for_status()
            return resp.json()

    async def _cancel_booking(self, parsed: ParsedIntent) -> Any:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.delete(
                f"{settings.BOOKING_SERVICE_URL}/bookings/{parsed.booking_id}"
            )
            resp.raise_for_status()
            return resp.json()

    async def _get_recommendations(self, user_id: str) -> Any:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.get(
                f"{settings.RECOMMENDATION_SERVICE_URL}/recommendations/{user_id}"
            )
            resp.raise_for_status()
            return resp.json()

    async def _get_booking_status(self, parsed: ParsedIntent) -> Any:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.get(
                f"{settings.BOOKING_SERVICE_URL}/bookings/{parsed.booking_id}"
            )
            resp.raise_for_status()
            return resp.json()

    def _build_message(self, parsed: ParsedIntent, data: Any) -> str:
        """Generate a human-readable summary of the response."""
        intent = parsed.intent
        if intent == "SEARCH_FLIGHTS":
            flights = data.get("flights", []) if isinstance(data, dict) else []
            if flights:
                cheapest = flights[0]
                return (
                    f"Found {len(flights)} flights from {parsed.origin} to "
                    f"{parsed.destination}. Cheapest option: "
                    f"{cheapest.get('airline', '')} at ₹{cheapest.get('price', '')}."
                )
            return f"No flights found from {parsed.origin} to {parsed.destination} on {parsed.date}."
        elif intent == "BOOK_FLIGHT":
            return f"Booking initiated. PNR: {data.get('pnr', 'N/A')}"
        elif intent == "CANCEL_BOOKING":
            return "Your booking has been cancelled successfully."
        elif intent == "GET_RECOMMENDATIONS":
            return "Here are personalised flight recommendations for you."
        return "Done!"
