"""
Upload Service - Orchestrates the complete upload process

This module coordinates file validation, rate limiting, and upload operations
to provide a unified interface for uploading tracks to SoundCloud.

Requirements: 2.1, 2.2, 2.4, 3.3
"""

from typing import Optional
from pathlib import Path

from app.models.schemas import TrackMetadata, UploadResult, Privacy
from app.services.file_validator import FileValidator, ValidationResult
from app.services.rate_limiter import RateLimiter
from app.services.soundcloud_client import SoundCloudClient, SoundCloudUploadResponse
from app.services.cookie_manager import CookieManager
from app.exceptions import (
    FileValidationError,
    RateLimitError,
    AuthenticationError,
    SoundCloudServiceError
)


class UploadService:
    """
    Orchestrates the complete upload process.
    
    This service coordinates validation, rate limiting, and upload operations,
    providing a unified interface for uploading tracks to SoundCloud.
    """
    
    def __init__(
        self,
        cookie_manager: CookieManager,
        file_validator: Optional[FileValidator] = None,
        rate_limiter: Optional[RateLimiter] = None,
        soundcloud_client: Optional[SoundCloudClient] = None
    ):
        """
        Initialize the UploadService.
        
        Args:
            cookie_manager: CookieManager instance for authentication
            file_validator: FileValidator instance (creates default if None)
            rate_limiter: RateLimiter instance (creates default if None)
            soundcloud_client: SoundCloudClient instance (creates default if None)
        """
        self.cookie_manager = cookie_manager
        self.file_validator = file_validator or FileValidator()
        self.rate_limiter = rate_limiter or RateLimiter()
        self.soundcloud_client = soundcloud_client or SoundCloudClient()
    
    def upload_track(self, file: bytes, metadata: TrackMetadata) -> UploadResult:
        """
        Upload track to SoundCloud with complete orchestration.
        
        This method coordinates all steps of the upload process:
        1. Validate file format and size
        2. Check rate limits
        3. Apply title defaults if needed
        4. Retrieve authentication cookies
        5. Upload to SoundCloud
        
        Args:
            file: MP3 file data as bytes
            metadata: Track metadata (title, description, tags, privacy)
            
        Returns:
            UploadResult with success status, track URL/ID, or error message
            
        Raises:
            FileValidationError: If file validation fails
            RateLimitError: If rate limit is exceeded
            AuthenticationError: If authentication fails
            SoundCloudServiceError: If SoundCloud API fails
        """
        # Step 1: Validate file
        validation_result = self.validate_file(file)
        if not validation_result.valid:
            raise FileValidationError(validation_result.error or "File validation failed")
        
        # Step 2: Check rate limits
        if not self.rate_limiter.can_upload():
            next_available = self.rate_limiter.get_next_available_time()
            from datetime import datetime
            retry_after = int((next_available - datetime.utcnow()).total_seconds())
            raise RateLimitError(
                f"Rate limit exceeded. Next upload available at {next_available.isoformat()}",
                retry_after=retry_after
            )
        
        # Step 3: Apply title defaults (use filename if no title provided)
        if not metadata.title or not metadata.title.strip():
            # Use filename as title, removing extension if present
            filename = metadata.filename or "Untitled"
            # Remove .mp3 extension if present
            if filename.lower().endswith('.mp3'):
                filename = filename[:-4]
            metadata.title = filename
        
        # Step 4: Retrieve authentication cookies
        cookies = self.cookie_manager.get_cookies()

        if cookies is None:
            raise AuthenticationError("Authentication required: No cookies stored")
        
        # Validate cookies
        if not self.cookie_manager.validate_cookies(cookies):
            raise AuthenticationError("Authentication failed: Invalid cookies")
        
        # Step 5: Upload to SoundCloud
        upload_response = self.soundcloud_client.upload_track(
            file=file,
            metadata=metadata,
            cookies=cookies
        )
        
        # Record successful upload for rate limiting
        self.rate_limiter.record_upload()
        
        return UploadResult(
            success=True,
            track_url=upload_response.track_url,
            track_id=upload_response.track_id
        )
    
    def validate_file(self, file: bytes) -> ValidationResult:
        """
        Validate MP3 file format and size.
        
        This is a wrapper around FileValidator.validate_file() for convenience.
        
        Args:
            file: MP3 file data as bytes
            
        Returns:
            ValidationResult indicating if file is valid and any error details
        """
        return self.file_validator.validate_file(file)
