# user-service/database.py
import motor.motor_asyncio
from config import settings


class Database:
    def __init__(self):
        self.users = None

    async def connect(self):
        client = motor.motor_asyncio.AsyncIOMotorClient(settings.MONGO_URL)
        db = client[settings.MONGO_DB_NAME]
        self.users = db["users"]
        await self.users.create_index("user_id", unique=True)
        await self.users.create_index("email",   unique=True)


db = Database()
