"""
Configuration settings for the MCP server.
"""
from pydantic_settings import BaseSettings
from typing import Optional
import os


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""
    
    # 기본 설정
    ENVIRONMENT: str = "development"
    LOG_LEVEL: str = "INFO"
    SERVER_PORT: int = 8080
    
    # API Keys
    GOOGLE_API_KEY: str = ""
    REPLICATE_API_TOKEN: str = ""
    FAL_API_KEY: str = ""
    ELEVENLABS_API_KEY: str = ""
    
    # AWS 설정
    S3_REGION: str = "ap-northeast-2"
    S3_ACCESS_KEY_ID: str = ""
    S3_SECRET_ACCESS_KEY: str = ""
    S3_BUCKET_NAME: str = "seunghoyoutubeai"
    CLOUDFRONT_DOMAIN: str = "https://dj9dzlr9m47i0.cloudfront.net"
    
    # Google OAuth (Vertex AI용)
    GOOGLE_OAUTH_CLIENT_ID: str = ""
    GOOGLE_OAUTH_CLIENT_SECRET: str = ""
    GOOGLE_PROJECT_ID: str = "bustling-winter-470809-n1"
    
    # PostgreSQL (데이터베이스)
    POSTGRES_HOST: str = "postgres"
    POSTGRES_PORT: int = 5432
    POSTGRES_USER: str = "n8n"
    POSTGRES_PASSWORD: str = "n8n_secure_password_123"
    POSTGRES_DB: str = "n8n"
    POSTGRES_URL: str = ""
    
    # MCP Server specific database settings
    MCP_DB_SCHEMA: str = "mcp_shorts_video"
    DB_POOL_SIZE: int = 5
    DB_MAX_OVERFLOW: int = 10
    
    # API URLs
    REPLICATE_BASE_URL: str = "https://api.replicate.com/v1"
    FAL_BASE_URL: str = "https://queue.fal.run/fal-ai/kling-video/v2/master"
    VERTEX_AI_BASE_URL: str = "https://us-central1-aiplatform.googleapis.com/v1"
    
    # Timeout settings (seconds)
    API_TIMEOUT: int = 300  # 5 minutes
    VIDEO_GENERATION_TIMEOUT: int = 600  # 10 minutes
    
    # Retry settings
    MAX_RETRIES: int = 3
    RETRY_DELAY: int = 30  # seconds
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = True
    
    def validate_required_keys(self) -> None:
        """Validate that required API keys are present."""
        # Only enforce required keys in production
        if not self.is_production:
            return
            
        required_keys = [
            "GOOGLE_API_KEY",
            "REPLICATE_API_TOKEN", 
            "FAL_API_KEY",
            "ELEVENLABS_API_KEY",
            "S3_ACCESS_KEY_ID",
            "S3_SECRET_ACCESS_KEY"
        ]
        
        missing_keys = []
        for key in required_keys:
            if not getattr(self, key):
                missing_keys.append(key)
        
        if missing_keys:
            raise ValueError(f"Missing required environment variables: {', '.join(missing_keys)}")
    
    @property
    def is_production(self) -> bool:
        """Check if running in production environment."""
        return self.ENVIRONMENT.lower() == "production"
    
    @property
    def is_development(self) -> bool:
        """Check if running in development environment."""
        return self.ENVIRONMENT.lower() == "development"
    
    @property
    def database_url(self) -> str:
        """Get PostgreSQL connection URL."""
        if self.POSTGRES_URL:
            return self.POSTGRES_URL
        return f"postgresql://{self.POSTGRES_USER}:{self.POSTGRES_PASSWORD}@{self.POSTGRES_HOST}:{self.POSTGRES_PORT}/{self.POSTGRES_DB}"


_settings: Optional[Settings] = None


def get_settings() -> Settings:
    """Get singleton settings instance."""
    global _settings
    if _settings is None:
        _settings = Settings()
        # Only validate in production to allow development without all keys
        if _settings.is_production:
            _settings.validate_required_keys()
    return _settings