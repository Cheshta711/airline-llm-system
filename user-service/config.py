# user-service/config.py
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    MONGO_URL:      str = "mongodb://mongo:27017"
    MONGO_DB_NAME:  str = "airline_booking"
    REDIS_URL:      str = "redis://redis:6379"
    JWT_SECRET_KEY: str = "super-secret-change-in-production"

    class Config:
        env_file = ".env"


settings = Settings()
