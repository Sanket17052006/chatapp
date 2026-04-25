from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    app_name: str = "ChatApp"
    debug: bool = True
    database_url: str = "postgresql://user:password@localhost:5432/chatapp"
    redis_url: str = "redis://localhost:6379"
    
    class Config:
        
        env_file = ".env"


settings = Settings()