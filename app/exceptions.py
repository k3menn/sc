"""
Custom exceptions for the SoundCloud Upload API

This module defines custom exception classes that map to specific
HTTP status codes and error responses.

Requirements: 7.1, 7.2, 7.3, 7.4, 7.5
"""

from typing import Optional, Any


class SoundCloudAPIException(Exception):
    """Base exception for all SoundCloud Upload API errors"""
    
    def __init__(
        self,
        message: str,
        code: str = "INTERNAL_ERROR",
        status_code: int = 500,
        details: Optional[Any] = None
    ):
        self.message = message
        self.code = code
        self.status_code = status_code
        self.details = details
        super().__init__(self.message)


class AuthenticationError(SoundCloudAPIException):
    """
    Exception raised for authentication failures
    
    Maps to HTTP 401 Unauthorized
    Requirements: 7.2
    """
    
    def __init__(self, message: str = "Authentication failed", details: Optional[Any] = None):
        super().__init__(
            message=message,
            code="AUTHENTICATION_ERROR",
            status_code=401,
            details=details
        )


class ValidationError(SoundCloudAPIException):
    """
    Exception raised for validation failures
    
    Maps to HTTP 400 Bad Request
    Requirements: 7.3
    """
    
    def __init__(self, message: str, details: Optional[Any] = None):
        super().__init__(
            message=message,
            code="VALIDATION_ERROR",
            status_code=400,
            details=details
        )


class RateLimitError(SoundCloudAPIException):
    """
    Exception raised when rate limits are exceeded
    
    Maps to HTTP 429 Too Many Requests
    Requirements: 7.4
    """
    
    def __init__(
        self,
        message: str = "Rate limit exceeded",
        retry_after: Optional[int] = None,
        details: Optional[Any] = None
    ):
        super().__init__(
            message=message,
            code="RATE_LIMIT_EXCEEDED",
            status_code=429,
            details=details or {"retry_after": retry_after}
        )
        self.retry_after = retry_after


class SoundCloudServiceError(SoundCloudAPIException):
    """
    Exception raised for SoundCloud API errors
    
    Maps to HTTP 502 Bad Gateway
    Requirements: 7.4
    """
    
    def __init__(self, message: str, details: Optional[Any] = None):
        super().__init__(
            message=message,
            code="SOUNDCLOUD_API_ERROR",
            status_code=502,
            details=details
        )


class FileValidationError(ValidationError):
    """
    Exception raised for file validation failures
    
    Subclass of ValidationError for file-specific issues
    Requirements: 7.3
    """
    
    def __init__(self, message: str, details: Optional[Any] = None):
        super().__init__(message=message, details=details)
        self.code = "FILE_VALIDATION_ERROR"


class CookieValidationError(ValidationError):
    """
    Exception raised for cookie validation failures
    
    Subclass of ValidationError for cookie-specific issues
    Requirements: 7.3
    """
    
    def __init__(self, message: str, details: Optional[Any] = None):
        super().__init__(message=message, details=details)
        self.code = "COOKIE_VALIDATION_ERROR"
