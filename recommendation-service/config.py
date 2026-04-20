# recommendation-service/config.py
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    BOOKING_SERVICE_URL: str = "http://booking-service:8002"
    REDIS_URL:           str = "redis://redis:6379"

    class Config:
        env_file = ".env"


settings = Settings()
