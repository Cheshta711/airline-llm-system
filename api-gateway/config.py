# api-gateway/config.py
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # Downstream service URLs (override via env vars in docker-compose)
    LLM_SERVICE_URL: str = "http://llm-service:8001"
    BOOKING_SERVICE_URL: str = "http://booking-service:8002"
    RECOMMENDATION_SERVICE_URL: str = "http://recommendation-service:8003"
    NOTIFICATION_SERVICE_URL: str = "http://notification-service:8004"
    USER_SERVICE_URL: str = "http://user-service:8005"

    JWT_SECRET_KEY: str = "super-secret-change-in-production"
    REDIS_URL: str = "redis://redis:6379"

    class Config:
        env_file = ".env"


settings = Settings()
