"""
Application Configuration

This module provides configuration management using environment variables
for rate limits, file size limits, cookie storage, and logging.

Requirements: 5.1, 5.4, 7.5
"""

import os
from pathlib import Path
from typing import Optional


class Config:
    """Application configuration loaded from environment variables"""
    
    # Rate Limiting Configuration (Requirements: 5.1)
    RATE_LIMIT_MAX_UPLOADS: int = int(os.getenv("RATE_LIMIT_MAX_UPLOADS", "5"))
    RATE_LIMIT_WINDOW_MINUTES: int = int(os.getenv("RATE_LIMIT_WINDOW_MINUTES", "10"))
    RATE_LIMIT_MIN_DELAY_SECONDS: int = int(os.getenv("RATE_LIMIT_MIN_DELAY_SECONDS", "30"))
    
    # File Validation Configuration (Requirements: 2.1)
    MAX_FILE_SIZE_MB: int = int(os.getenv("MAX_FILE_SIZE_MB", "500"))
    MAX_FILE_SIZE_BYTES: int = MAX_FILE_SIZE_MB * 1024 * 1024
    
    # Cookie Storage Configuration (Requirements: 1.4)
    COOKIE_KEY_PATH: str = os.getenv("COOKIE_KEY_PATH", "data/cookie.key")
    COOKIE_DATA_PATH: str = os.getenv("COOKIE_DATA_PATH", "data/cookies.enc")
    
    # Logging Configuration (Requirements: 5.4, 7.5)
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")
    LOG_FILE: str = os.getenv("LOG_FILE", "app.log")
    LOG_MAX_BYTES: int = int(os.getenv("LOG_MAX_BYTES", str(10 * 1024 * 1024)))  # 10MB default
    LOG_BACKUP_COUNT: int = int(os.getenv("LOG_BACKUP_COUNT", "5"))
    LOG_FORMAT: str = os.getenv(
        "LOG_FORMAT",
        "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    )
    
    # CORS Configuration
    CORS_ORIGINS: list[str] = os.getenv("CORS_ORIGINS", "*").split(",")
    
    # Server Configuration
    HOST: str = os.getenv("HOST", "0.0.0.0")
    PORT: int = int(os.getenv("PORT", "8000"))
    RELOAD: bool = os.getenv("RELOAD", "true").lower() == "true"
    
    @classmethod
    def validate(cls) -> None:
        """Validate configuration values"""
        if cls.RATE_LIMIT_MAX_UPLOADS <= 0:
            raise ValueError("RATE_LIMIT_MAX_UPLOADS must be positive")
        
        if cls.RATE_LIMIT_WINDOW_MINUTES <= 0:
            raise ValueError("RATE_LIMIT_WINDOW_MINUTES must be positive")
        
        if cls.MAX_FILE_SIZE_MB <= 0:
            raise ValueError("MAX_FILE_SIZE_MB must be positive")
        
        if cls.LOG_LEVEL not in ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]:
            raise ValueError(f"Invalid LOG_LEVEL: {cls.LOG_LEVEL}")
    
    @classmethod
    def get_cookie_key_path(cls) -> Path:
        """Get the cookie encryption key path"""
        return Path(cls.COOKIE_KEY_PATH)

    @classmethod
    def get_cookie_data_path(cls) -> Path:
        """Get the encrypted cookie data path"""
        return Path(cls.COOKIE_DATA_PATH)
    
    @classmethod
    def get_log_file_path(cls) -> Path:
        """Get the log file path as a Path object"""
        return Path(cls.LOG_FILE)


# Validate configuration on import
Config.validate()
