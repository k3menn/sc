"""
Error handling middleware for the SoundCloud Upload API

This module provides middleware that catches exceptions and converts them
to standardized ErrorResponse format with appropriate HTTP status codes.

Requirements: 7.1, 7.5
"""

import logging
from logging.handlers import RotatingFileHandler
from typing import Callable
from fastapi import Request, Response
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from app.exceptions import SoundCloudAPIException
from app.models.schemas import ErrorResponse, ErrorDetail
from app.config import Config

# Configure logging
logger = logging.getLogger(__name__)


class ErrorHandlerMiddleware(BaseHTTPMiddleware):
    """
    Middleware that catches exceptions and converts them to ErrorResponse format
    
    This middleware:
    - Catches all exceptions during request processing
    - Maps exception types to appropriate HTTP status codes
    - Converts exceptions to standardized ErrorResponse format
    - Logs all errors with sufficient detail for debugging
    
    Requirements: 7.1, 7.5
    """
    
    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        """
        Process request and handle any exceptions
        
        Args:
            request: The incoming HTTP request
            call_next: The next middleware or route handler
            
        Returns:
            Response object (either successful or error response)
        """
        try:
            # Process the request
            response = await call_next(request)
            return response
            
        except SoundCloudAPIException as exc:
            # Handle custom API exceptions
            logger.error(
                f"API Exception: {exc.code} - {exc.message}",
                extra={
                    "code": exc.code,
                    "status_code": exc.status_code,
                    "details": exc.details,
                    "path": request.url.path,
                    "method": request.method,
                }
            )
            
            # Create error response
            error_response = ErrorResponse(
                success=False,
                error=ErrorDetail(
                    code=exc.code,
                    message=exc.message,
                    details=exc.details
                )
            )
            
            # Add retry-after header for rate limit errors
            headers = {}
            if exc.status_code == 429 and hasattr(exc, 'retry_after') and exc.retry_after:
                headers["Retry-After"] = str(exc.retry_after)
            
            return JSONResponse(
                status_code=exc.status_code,
                content=error_response.model_dump(),
                headers=headers
            )
            
        except ValueError as exc:
            # Handle validation errors from Pydantic or other sources
            logger.error(
                f"Validation Error: {str(exc)}",
                extra={
                    "path": request.url.path,
                    "method": request.method,
                }
            )
            
            error_response = ErrorResponse(
                success=False,
                error=ErrorDetail(
                    code="VALIDATION_ERROR",
                    message=str(exc),
                    details=None
                )
            )
            
            return JSONResponse(
                status_code=400,
                content=error_response.model_dump()
            )
            
        except Exception as exc:
            # Handle unexpected errors
            logger.exception(
                f"Unexpected Error: {str(exc)}",
                extra={
                    "path": request.url.path,
                    "method": request.method,
                }
            )
            
            error_response = ErrorResponse(
                success=False,
                error=ErrorDetail(
                    code="INTERNAL_ERROR",
                    message=f"An unexpected error occurred: {str(exc)}",
                    details=None
                )
            )
            
            return JSONResponse(
                status_code=500,
                content=error_response.model_dump()
            )


def setup_logging():
    """
    Configure logging for the application using configuration settings
    
    Sets up logging format, level, and handlers for error tracking with
    rotating file handler to manage log file size.
    
    Requirements: 7.5
    """
    # Create rotating file handler
    file_handler = RotatingFileHandler(
        Config.LOG_FILE,
        maxBytes=Config.LOG_MAX_BYTES,
        backupCount=Config.LOG_BACKUP_COUNT
    )
    file_handler.setLevel(getattr(logging, Config.LOG_LEVEL))
    
    # Create console handler
    console_handler = logging.StreamHandler()
    console_handler.setLevel(getattr(logging, Config.LOG_LEVEL))
    
    # Create formatter
    formatter = logging.Formatter(Config.LOG_FORMAT)
    file_handler.setFormatter(formatter)
    console_handler.setFormatter(formatter)
    
    # Configure root logger
    logging.basicConfig(
        level=getattr(logging, Config.LOG_LEVEL),
        handlers=[console_handler, file_handler]
    )
    
    # Set specific log levels for different modules
    logging.getLogger('app').setLevel(getattr(logging, Config.LOG_LEVEL))
    logging.getLogger('uvicorn').setLevel(logging.INFO)
