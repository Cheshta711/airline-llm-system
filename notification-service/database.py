# notification-service/database.py
import motor.motor_asyncio
from config import settings


class Database:
    def __init__(self):
        self.notifications = None

    async def connect(self):
        client = motor.motor_asyncio.AsyncIOMotorClient(settings.MONGO_URL)
        db = client[settings.MONGO_DB_NAME]
        self.notifications = db["notifications"]
        await self.notifications.create_index("user_id")
        await self.notifications.create_index("sent_at")


db = Database()
