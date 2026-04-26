from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    app_name: str = "ChatApp"
    debug: bool = True
    database_url: str = "postgresql+asyncpg://user:password@localhost:5432/chatapp"
    redis_url: str = "redis://localhost:6379"

    secret_key: str = "changeme"
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 30

    class Config:
        env_file = ".env"


settings = Settings()