"""
Authentication API Router

This module provides REST API endpoints for managing SoundCloud authentication cookies.

Requirements: 6.1
"""

from fastapi import APIRouter, status, Depends
from app.models.schemas import CookieData, CookieResponse
from app.services.cookie_manager import CookieManager

# Create router instance
router = APIRouter(prefix="/api/auth", tags=["authentication"])


def get_cookie_manager() -> CookieManager:
    """Dependency injection for CookieManager"""
    from app.main import cookie_manager
    return cookie_manager


@router.post(
    "/cookies",
    response_model=CookieResponse,
    status_code=status.HTTP_200_OK,
)
async def store_cookies(
    cookies: CookieData,
    cookie_manager: CookieManager = Depends(get_cookie_manager)
) -> CookieResponse:
    """
    Store SoundCloud authentication cookies.
    
    This endpoint accepts SoundCloud authentication cookies and stores them
    securely for use in subsequent upload requests.
    
    Args:
        cookies: CookieData containing oauth_token, sc_anonymous_id, and other cookies
        
    Returns:
        CookieResponse indicating success or failure
        
    Raises:
        CookieValidationError: If cookie validation fails (handled by middleware)
        
    Requirements: 6.1
    """
    # Store cookies (will raise CookieValidationError if invalid)
    cookie_manager.store_cookies(cookies)
    
    return CookieResponse(
        success=True,
        message="Cookies stored successfully"
    )
