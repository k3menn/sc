"""
Upload API Router

This module provides REST API endpoints for uploading MP3 files to SoundCloud.

Requirements: 6.2
"""

from fastapi import APIRouter, UploadFile, File, Form, status, Depends
from typing import Optional

from app.models.schemas import (
    TrackMetadata,
    UploadResult,
    Privacy
)
from app.services.upload_service import UploadService
from app.exceptions import ValidationError

# Create router instance
router = APIRouter(prefix="/api", tags=["upload"])


def get_upload_service() -> UploadService:
    """Dependency injection for UploadService"""
    from app.main import upload_service
    return upload_service


@router.post(
    "/upload",
    response_model=UploadResult,
    status_code=status.HTTP_200_OK,
)
async def upload_track(
    file: UploadFile = File(..., description="MP3 file to upload"),
    title: Optional[str] = Form(None, description="Track title (optional, defaults to filename)"),
    description: Optional[str] = Form(None, description="Track description (optional)"),
    tags: Optional[str] = Form(None, description="Comma-separated tags (optional)"),
    privacy: Optional[str] = Form("public", description="Privacy setting: public, private, or unlisted"),
    upload_service: UploadService = Depends(get_upload_service)
) -> UploadResult:
    """
    Upload an MP3 file to SoundCloud.
    
    This endpoint accepts an MP3 file and optional metadata, validates the file,
    checks rate limits, and uploads the track to SoundCloud using stored cookies.
    
    Args:
        file: MP3 file to upload (multipart/form-data)
        title: Track title (optional, defaults to filename)
        description: Track description (optional)
        tags: Comma-separated tags (optional)
        privacy: Privacy setting - public, private, or unlisted (default: public)
        
    Returns:
        UploadResult with success status, track URL/ID, or error message
        
    Raises:
        ValidationError: If validation fails (handled by middleware)
        AuthenticationError: If authentication fails (handled by middleware)
        RateLimitError: If rate limit exceeded (handled by middleware)
        SoundCloudServiceError: If upload fails (handled by middleware)
        
    Requirements: 6.2
    """
    # Validate file type
    if not file.filename or not file.filename.lower().endswith('.mp3'):
        raise ValidationError(
            "Only MP3 files are supported",
            details={"filename": file.filename}
        )
    
    # Read file content
    file_content = await file.read()
    
    # Parse tags if provided
    tag_list = None
    if tags:
        tag_list = [tag.strip() for tag in tags.split(',') if tag.strip()]
    
    # Validate privacy setting
    try:
        privacy_enum = Privacy(privacy) if privacy else Privacy.PRIVATE
    except ValueError:
        raise ValidationError(
            "Privacy must be one of: public, private, unlisted",
            details={"provided": privacy}
        )
    
    # Create metadata object
    metadata = TrackMetadata(
        title=title,
        description=description,
        tags=tag_list,
        privacy=privacy_enum,
        filename=file.filename
    )
    
    # Upload track (exceptions will be caught by middleware)
    result = upload_service.upload_track(file=file_content, metadata=metadata)
    
    return result
