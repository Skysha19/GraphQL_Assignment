from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field, validator


class Settings(BaseSettings):
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )
    
    DATABASE_URL: str = Field(default="sqlite+aiosqlite:///./login_service.db")
    
    SECRET_KEY: str = Field(default="context_inference_graphql_assignment_prod_secure_enhanced_9PK01R-POL8pbwam_2026")
    JWT_ALGORITHM: str = Field(default="HS256")
    JWT_EXPIRY_MINUTES: int = Field(default=60, gt=0, le=1440)
    
    PASSWORD_HASH_TIME_COST: int = Field(default=2, ge=1, le=10)
    PASSWORD_HASH_MEMORY_COST: int = Field(default=65536, ge=8192)
    PASSWORD_HASH_PARALLELISM: int = Field(default=1, ge=1, le=8)
    
    MAX_LOGIN_ATTEMPTS: int = Field(default=5, ge=1, le=100)
    LOCKOUT_DURATION_MINUTES: int = Field(default=15, ge=1, le=1440)
    
    MFA_CODE_EXPIRY_MINUTES: int = Field(default=5, ge=1, le=30)
    MFA_CODE_LENGTH: int = Field(default=6, ge=4, le=8)
    
    LOG_LEVEL: str = Field(default="INFO")
    LOG_JSON: bool = Field(default=False)
    
    ENABLE_METRICS: bool = Field(default=True)
    METRICS_PORT: int = Field(default=9090, ge=1024, le=65535)
    
    @validator("SECRET_KEY")
    def validate_secret_key(cls, v):
        if v == "dev-secret-key-change-in-production":
            import warnings
            warnings.warn(
                "Using default SECRET_KEY! Set a secure key in production.",
                UserWarning
            )
        elif len(v) < 32:
            raise ValueError("SECRET_KEY must be at least 32 characters long")
        return v
    
    @validator("LOG_LEVEL")
    def validate_log_level(cls, v):
        valid_levels = ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]
        if v.upper() not in valid_levels:
            raise ValueError(f"LOG_LEVEL must be one of {valid_levels}")
        return v.upper()


@lru_cache()
def get_settings() -> Settings:
    return Settings()
