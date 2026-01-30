"""
SoundCloud Upload API - Main application entry point

This module initializes the FastAPI application and configures
the REST API endpoints for uploading MP3 files to SoundCloud.

Requirements: All
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import auth, upload
from app.models.schemas import HealthResponse
from app.services.cookie_manager import CookieManager
from app.services.rate_limiter import RateLimiter
from app.services.soundcloud_client import SoundCloudClient
from app.services.upload_service import UploadService
from app.middleware import ErrorHandlerMiddleware, setup_logging
from app.config import Config

# Setup logging
setup_logging()

# Create FastAPI application instance
app = FastAPI(
    title="SoundCloud Upload API",
    description="REST API service for uploading MP3 files to SoundCloud using cookie-based authentication",
    version="0.1.0",
)

# Add error handling middleware
app.add_middleware(ErrorHandlerMiddleware)

# Configure CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=Config.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize core services
# These are initialized at application startup and shared across requests
cookie_manager = CookieManager()
rate_limiter = RateLimiter()
soundcloud_client = SoundCloudClient()
upload_service = UploadService(
    cookie_manager=cookie_manager,
    rate_limiter=rate_limiter,
    soundcloud_client=soundcloud_client
)

# Register API routers
app.include_router(auth.router)
app.include_router(upload.router)


@app.get("/")
async def root():
    """Root endpoint - API information"""
    return {
        "name": "SoundCloud Upload API",
        "version": "0.1.0",
        "status": "running",
    }


@app.get("/api/health", response_model=HealthResponse)
async def health_check() -> HealthResponse:
    """
    Health check endpoint
    
    Returns the service status and authentication state by checking
    if cookies are stored and valid.
    
    Returns:
        HealthResponse with status, authenticated flag, and message
    
    Requirements: 6.3
    """
    # Check if cookies are stored and valid
    cookies = cookie_manager.get_cookies()
    authenticated = False
    
    if cookies is not None:
        authenticated = cookie_manager.validate_cookies(cookies)
    
    return HealthResponse(
        status="ok",
        authenticated=authenticated,
        message="Service is running" if authenticated else "Service is running (not authenticated)"
    )


if __name__ == "__main__":
    import uvicorn
    
    uvicorn.run(
        "app.main:app",
        host=Config.HOST,
        port=Config.PORT,
        reload=Config.RELOAD,
    )
