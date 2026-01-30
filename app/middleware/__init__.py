"""Middleware package for the SoundCloud Upload API"""

from app.middleware.error_handler import ErrorHandlerMiddleware, setup_logging

__all__ = ["ErrorHandlerMiddleware", "setup_logging"]
