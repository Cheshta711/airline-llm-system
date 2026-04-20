# notification-service/config.py
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    MONGO_URL:               str = "mongodb://mongo:27017"
    MONGO_DB_NAME:           str = "airline_booking"
    KAFKA_BOOTSTRAP_SERVERS: str = "kafka:9092"

    class Config:
        env_file = ".env"


settings = Settings()
