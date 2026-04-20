# booking-service/database.py
"""Async MongoDB client using Motor."""

import motor.motor_asyncio
from config import settings


class Database:
    def __init__(self):
        self.client = None
        self.flights  = None
        self.bookings = None

    async def connect(self):
        self.client = motor.motor_asyncio.AsyncIOMotorClient(settings.MONGO_URL)
        database = self.client[settings.MONGO_DB_NAME]
        self.flights  = database["flights"]
        self.bookings = database["bookings"]

        # Indexes for fast lookups
        await self.flights.create_index([("origin", 1), ("destination", 1), ("departure_date", 1)])
        await self.flights.create_index("flight_id", unique=True)
        await self.bookings.create_index("booking_id", unique=True)
        await self.bookings.create_index("user_id")


db = Database()
