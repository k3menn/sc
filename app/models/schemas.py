"""Pydantic models for API requests and responses"""

from typing import Optional, Any
from enum import Enum
from pydantic import BaseModel, Field, field_validator


class Privacy(str, Enum):
    """Privacy settings for uploaded tracks"""
    PUBLIC = "public"
    PRIVATE = "private"
    UNLISTED = "unlisted"


class CookieData(BaseModel):
    """SoundCloud authentication cookies - raw cookie string"""
    cookies: str = Field(
        ...,
        min_length=1,
        description="Full cookie string from browser (copy from Developer Tools)",
        examples=["oauth_token=2-312569-123456789-AbCdEfGh; datadome=xyz123; sc_tracking_anonymous_id=%22uuid%22"]
    )

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "cookies": "oauth_token=2-312569-123456789-AbCdEfGh; datadome=xyz123; sc_tracking_anonymous_id=%22uuid%22"
                }
            ]
        }
    }

    @field_validator('cookies')
    @classmethod
    def validate_not_empty(cls, v: str) -> str:
        """Ensure cookie string is not empty"""
        if not v or not v.strip():
            raise ValueError("Cookie string cannot be empty")
        return v.strip()


class TrackMetadata(BaseModel):
    """Metadata for track upload"""
    title: Optional[str] = Field(None, description="Track title")
    description: Optional[str] = Field(None, description="Track description")
    tags: Optional[list[str]] = Field(None, description="Track tags")
    privacy: Privacy = Field(Privacy.PUBLIC, description="Privacy setting")
    filename: str = Field("", description="Original filename")

    @field_validator('title', 'description')
    @classmethod
    def validate_string_length(cls, v: Optional[str]) -> Optional[str]:
        """Validate string fields don't exceed reasonable limits"""
        if v is not None and len(v) > 5000:
            raise ValueError("Field exceeds maximum length of 5000 characters")
        return v

    @field_validator('tags')
    @classmethod
    def validate_tags(cls, v: Optional[list[str]]) -> Optional[list[str]]:
        """Validate tags list"""
        if v is not None:
            if len(v) > 50:
                raise ValueError("Maximum 50 tags allowed")
            for tag in v:
                if len(tag) > 100:
                    raise ValueError("Tag exceeds maximum length of 100 characters")
        return v


class UploadResult(BaseModel):
    """Result of track upload operation"""
    success: bool = Field(..., description="Whether upload was successful")
    track_url: Optional[str] = Field(None, description="URL of uploaded track")
    track_id: Optional[str] = Field(None, description="SoundCloud track ID")
    error: Optional[str] = Field(None, description="Error message if upload failed")

    @field_validator('track_url', 'track_id')
    @classmethod
    def validate_success_fields(cls, v: Optional[str], info) -> Optional[str]:
        """Ensure track_url and track_id are present when success is True"""
        # Note: This validation happens per-field, so we can't check 'success' here
        # The validation will be done at the service layer
        return v


class ErrorDetail(BaseModel):
    """Detailed error information"""
    code: str = Field(..., description="Error code")
    message: str = Field(..., description="Human-readable error message")
    details: Optional[Any] = Field(None, description="Additional error details")


class ErrorResponse(BaseModel):
    """Standardized error response"""
    success: bool = Field(False, description="Always False for errors")
    error: ErrorDetail = Field(..., description="Error details")


class UploadRequest(BaseModel):
    """Request model for file upload"""
    title: Optional[str] = Field(None, description="Track title")
    description: Optional[str] = Field(None, description="Track description")
    tags: Optional[str] = Field(None, description="Comma-separated tags")
    privacy: Optional[str] = Field(
        default="public",
        pattern="^(public|private|unlisted)$",
        description="Privacy setting"
    )

    @field_validator('privacy')
    @classmethod
    def validate_privacy(cls, v: Optional[str]) -> str:
        """Validate privacy setting"""
        if v is None:
            return "public"
        if v not in ["public", "private", "unlisted"]:
            raise ValueError("Privacy must be one of: public, private, unlisted")
        return v


class CookieResponse(BaseModel):
    """Response for cookie storage operation"""
    success: bool = Field(..., description="Whether operation was successful")
    message: str = Field(..., description="Status message")


class HealthResponse(BaseModel):
    """Response for health check endpoint"""
    status: str = Field(..., description="Service status")
    authenticated: bool = Field(..., description="Whether cookies are stored and valid")
    message: str = Field(..., description="Status message")
