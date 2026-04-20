# llm-service/config.py
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    OPENAI_API_KEY: str = "sk-placeholder"
    BOOKING_SERVICE_URL: str = "http://booking-service:8002"
    RECOMMENDATION_SERVICE_URL: str = "http://recommendation-service:8003"
    REDIS_URL: str = "redis://redis:6379"

    class Config:
        env_file = ".env"


settings = Settings()
