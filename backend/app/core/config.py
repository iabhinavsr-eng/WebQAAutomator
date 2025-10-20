from pydantic_settings import BaseSettings
from typing import Optional
import os

class Settings(BaseSettings):
    PROJECT_NAME: str = "WebQA Automator"
    VERSION: str = "1.0.0"
    API_V1_STR: str = "/api"
    
    DATABASE_URL: str = os.getenv("DATABASE_URL", "")
    
    JWT_SECRET: str = os.getenv("JWT_SECRET", os.getenv("SESSION_SECRET", "your-secret-key-change-in-production"))
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 7  # 7 days
    
    PAGESPEED_API_KEY: Optional[str] = os.getenv("PAGESPEED_API_KEY", None)
    
    MAX_PAGES_TO_CRAWL: int = 400
    REQUEST_TIMEOUT: int = 10
    MAX_CONCURRENT_REQUESTS: int = 10
    
    REPORTS_DIR: str = "reports"
    SCREENSHOTS_DIR: str = "screenshots"
    
    class Config:
        case_sensitive = True
        env_file = ".env"

settings = Settings()
