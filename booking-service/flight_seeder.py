# booking-service/flight_seeder.py
"""
Seeds MongoDB with realistic sample flight data for Indian routes.
Only inserts if the collection is empty (idempotent).
"""

from datetime import datetime, timedelta
import random
from utils.id_generator import generate_id
from utils.logger import get_logger

logger = get_logger("booking-service:seeder")

ROUTES = [
    ("BOM", "BLR"), ("BLR", "BOM"),
    ("DEL", "BOM"), ("BOM", "DEL"),
    ("DEL", "BLR"), ("BLR", "DEL"),
    ("HYD", "DEL"), ("DEL", "HYD"),
    ("MAA", "BOM"), ("BOM", "MAA"),
    ("CCU", "DEL"), ("DEL", "CCU"),
    ("GOI", "BOM"), ("BOM", "GOI"),
]

AIRLINES = [
    ("IndiGo",      "6E"),
    ("Air India",   "AI"),
    ("SpiceJet",    "SG"),
    ("Vistara",     "UK"),
    ("Go First",    "G8"),
]

# Generate flights for next 7 days
def _generate_flights():
    today = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
    flights = []

    for day_offset in range(7):
        travel_date = today + timedelta(days=day_offset)
        date_str = travel_date.strftime("%Y-%m-%d")

        for origin, destination in ROUTES:
            # 4–6 flights per route per day
            num_flights = random.randint(4, 6)
            for _ in range(num_flights):
                airline_name, airline_code = random.choice(AIRLINES)
                flight_number = f"{airline_code}{random.randint(100, 999)}"
                dep_hour   = random.randint(5, 23)
                dep_minute = random.choice([0, 15, 30, 45])
                duration   = random.randint(90, 180)          # minutes

                dep_dt = travel_date.replace(hour=dep_hour, minute=dep_minute)
                arr_dt = dep_dt + timedelta(minutes=duration)

                price = round(random.uniform(2500, 15000), 2)

                flights.append({
                    "flight_id":        generate_id("FL"),
                    "airline":          airline_name,
                    "flight_number":    flight_number,
                    "origin":           origin,
                    "destination":      destination,
                    "departure_time":   dep_dt.isoformat(),
                    "arrival_time":     arr_dt.isoformat(),
                    "departure_hour":   dep_hour,
                    "departure_date":   date_str,
                    "duration_minutes": duration,
                    "price":            price,
                    "seats_available":  random.randint(5, 120),
                    "stops":            0,
                    "aircraft_type":    random.choice(["A320", "B737", "A321", "ATR72"]),
                })

    return flights


async def seed_flights(db):
    count = await db.flights.count_documents({})
    if count > 0:
        logger.info(f"Flights already seeded ({count} docs). Skipping.")
        return

    flights = _generate_flights()
    await db.flights.insert_many(flights)
    logger.info(f"Seeded {len(flights)} sample flights into MongoDB.")
