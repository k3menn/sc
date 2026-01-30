"""Unit tests for UploadService orchestration

Tests successful upload flow, validation failure handling, and rate limit handling.
Requirements: 2.1, 2.2, 2.4
"""

import pytest
from unittest.mock import Mock, MagicMock
from datetime import datetime, timedelta

from app.services.upload_service import UploadService
from app.services.cookie_manager import CookieManager
from app.services.file_validator import FileValidator, ValidationResult
from app.services.rate_limiter import RateLimiter
from app.services.soundcloud_client import SoundCloudClient, SoundCloudUploadResponse
from app.models.schemas import TrackMetadata, Privacy, CookieData, UploadResult


class TestUploadOrchestration:
    """Test suite for upload orchestration logic"""
    
    def setup_method(self):
        """Set up test fixtures"""
        # Create mock dependencies
        self.mock_cookie_manager = Mock(spec=CookieManager)
        self.mock_file_validator = Mock(spec=FileValidator)
        self.mock_rate_limiter = Mock(spec=RateLimiter)
        self.mock_soundcloud_client = Mock(spec=SoundCloudClient)
        
        # Create UploadService with mocked dependencies
        self.upload_service = UploadService(
            cookie_manager=self.mock_cookie_manager,
            file_validator=self.mock_file_validator,
            rate_limiter=self.mock_rate_limiter,
            soundcloud_client=self.mock_soundcloud_client
        )
        
        # Default test data
        self.test_file = b"fake_mp3_data"
        self.test_metadata = TrackMetadata(
            title="Test Track",
            description="Test Description",
            filename="test.mp3"
        )
        self.test_cookies = CookieData(
            oauth_token="test_token",
            sc_anonymous_id="test_id"
        )
    
    def test_successful_upload_flow(self):
        """
        Test successful upload flow with all components working correctly.
        
        Validates: Requirements 2.1, 2.2, 2.4
        """
        # Configure mocks for successful upload
        self.mock_file_validator.validate_file.return_value = ValidationResult(valid=True)
        self.mock_rate_limiter.can_upload.return_value = True
        self.mock_cookie_manager.get_cookies.return_value = self.test_cookies
        self.mock_cookie_manager.validate_cookies.return_value = True
        self.mock_soundcloud_client.upload_track.return_value = SoundCloudUploadResponse(
            track_url="https://soundcloud.com/user/test-track",
            track_id="12345",
            permalink="test-track"
        )
        
        # Execute upload
        result = self.upload_service.upload_track(self.test_file, self.test_metadata)
        
        # Verify result
        assert result.success is True
        assert result.track_url == "https://soundcloud.com/user/test-track"
        assert result.track_id == "12345"
        assert result.error is None
        
        # Verify all components were called in correct order
        self.mock_file_validator.validate_file.assert_called_once_with(self.test_file)
        self.mock_rate_limiter.can_upload.assert_called_once()
        self.mock_cookie_manager.get_cookies.assert_called_once()
        self.mock_cookie_manager.validate_cookies.assert_called_once_with(self.test_cookies)
        self.mock_soundcloud_client.upload_track.assert_called_once()
        self.mock_rate_limiter.record_upload.assert_called_once()
    
    def test_validation_failure_file_too_large(self):
        """
        Test that file size validation failure is handled correctly.
        
        Validates: Requirements 2.1
        """
        # Configure mock to return validation failure
        self.mock_file_validator.validate_file.return_value = ValidationResult(
            valid=False,
            error="File size (600.00MB) exceeds maximum allowed size (500MB)"
        )
        
        # Execute upload
        result = self.upload_service.upload_track(self.test_file, self.test_metadata)
        
        # Verify result
        assert result.success is False
        assert result.error == "File size (600.00MB) exceeds maximum allowed size (500MB)"
        assert result.track_url is None
        assert result.track_id is None
        
        # Verify validation was called but upload was not attempted
        self.mock_file_validator.validate_file.assert_called_once_with(self.test_file)
        self.mock_rate_limiter.can_upload.assert_not_called()
        self.mock_soundcloud_client.upload_track.assert_not_called()
        self.mock_rate_limiter.record_upload.assert_not_called()
    
    def test_validation_failure_invalid_mp3(self):
        """
        Test that MP3 format validation failure is handled correctly.
        
        Validates: Requirements 2.2
        """
        # Configure mock to return validation failure
        self.mock_file_validator.validate_file.return_value = ValidationResult(
            valid=False,
            error="File is not a valid MP3: MP3 header not found"
        )
        
        # Execute upload
        result = self.upload_service.upload_track(self.test_file, self.test_metadata)
        
        # Verify result
        assert result.success is False
        assert "not a valid MP3" in result.error
        assert result.track_url is None
        assert result.track_id is None
        
        # Verify validation was called but upload was not attempted
        self.mock_file_validator.validate_file.assert_called_once()
        self.mock_soundcloud_client.upload_track.assert_not_called()
    
    def test_rate_limit_exceeded(self):
        """
        Test that rate limit enforcement prevents uploads when limit is exceeded.
        
        Validates: Requirements 5.1, 5.2
        """
        # Configure mocks
        self.mock_file_validator.validate_file.return_value = ValidationResult(valid=True)
        self.mock_rate_limiter.can_upload.return_value = False
        next_available = datetime.utcnow() + timedelta(minutes=5)
        self.mock_rate_limiter.get_next_available_time.return_value = next_available
        
        # Execute upload
        result = self.upload_service.upload_track(self.test_file, self.test_metadata)
        
        # Verify result
        assert result.success is False
        assert "Rate limit exceeded" in result.error
        assert next_available.isoformat() in result.error
        assert result.track_url is None
        assert result.track_id is None
        
        # Verify rate limiter was checked but upload was not attempted
        self.mock_file_validator.validate_file.assert_called_once()
        self.mock_rate_limiter.can_upload.assert_called_once()
        self.mock_rate_limiter.get_next_available_time.assert_called_once()
        self.mock_soundcloud_client.upload_track.assert_not_called()
        self.mock_rate_limiter.record_upload.assert_not_called()
    
    def test_missing_cookies(self):
        """
        Test that missing authentication cookies are handled correctly.
        
        Validates: Requirements 1.1, 1.2
        """
        # Configure mocks
        self.mock_file_validator.validate_file.return_value = ValidationResult(valid=True)
        self.mock_rate_limiter.can_upload.return_value = True
        self.mock_cookie_manager.get_cookies.return_value = None  # No cookies stored
        
        # Execute upload
        result = self.upload_service.upload_track(self.test_file, self.test_metadata)
        
        # Verify result
        assert result.success is False
        assert "Authentication required" in result.error
        assert "No cookies stored" in result.error
        assert result.track_url is None
        assert result.track_id is None
        
        # Verify upload was not attempted
        self.mock_soundcloud_client.upload_track.assert_not_called()
    
    def test_invalid_cookies(self):
        """
        Test that invalid cookies are handled correctly.
        
        Validates: Requirements 1.3
        """
        # Configure mocks
        self.mock_file_validator.validate_file.return_value = ValidationResult(valid=True)
        self.mock_rate_limiter.can_upload.return_value = True
        self.mock_cookie_manager.get_cookies.return_value = self.test_cookies
        self.mock_cookie_manager.validate_cookies.return_value = False  # Invalid cookies
        
        # Execute upload
        result = self.upload_service.upload_track(self.test_file, self.test_metadata)
        
        # Verify result
        assert result.success is False
        assert "Authentication failed" in result.error
        assert "Invalid cookies" in result.error
        assert result.track_url is None
        assert result.track_id is None
        
        # Verify upload was not attempted
        self.mock_soundcloud_client.upload_track.assert_not_called()
    
    def test_soundcloud_upload_failure(self):
        """
        Test that SoundCloud upload failures are handled correctly.
        
        Validates: Requirements 2.5
        """
        # Configure mocks
        self.mock_file_validator.validate_file.return_value = ValidationResult(valid=True)
        self.mock_rate_limiter.can_upload.return_value = True
        self.mock_cookie_manager.get_cookies.return_value = self.test_cookies
        self.mock_cookie_manager.validate_cookies.return_value = True
        self.mock_soundcloud_client.upload_track.side_effect = Exception("SoundCloud API error: 500")
        
        # Execute upload
        result = self.upload_service.upload_track(self.test_file, self.test_metadata)
        
        # Verify result
        assert result.success is False
        assert "Upload failed" in result.error
        assert "SoundCloud API error" in result.error
        assert result.track_url is None
        assert result.track_id is None
        
        # Verify upload was attempted but not recorded (due to failure)
        self.mock_soundcloud_client.upload_track.assert_called_once()
        self.mock_rate_limiter.record_upload.assert_not_called()
    
    def test_validate_file_wrapper(self):
        """Test that validate_file wrapper correctly delegates to FileValidator"""
        # Configure mock
        expected_result = ValidationResult(valid=True)
        self.mock_file_validator.validate_file.return_value = expected_result
        
        # Call wrapper
        result = self.upload_service.validate_file(self.test_file)
        
        # Verify delegation
        assert result == expected_result
        self.mock_file_validator.validate_file.assert_called_once_with(self.test_file)
    
    def test_upload_records_rate_limit_only_on_success(self):
        """
        Test that rate limiter only records upload on successful completion.
        
        Validates: Requirements 5.1, 5.2
        """
        # Test 1: Successful upload should record
        self.mock_file_validator.validate_file.return_value = ValidationResult(valid=True)
        self.mock_rate_limiter.can_upload.return_value = True
        self.mock_cookie_manager.get_cookies.return_value = self.test_cookies
        self.mock_cookie_manager.validate_cookies.return_value = True
        self.mock_soundcloud_client.upload_track.return_value = SoundCloudUploadResponse(
            track_url="https://soundcloud.com/user/track",
            track_id="12345",
            permalink="track"
        )
        
        result = self.upload_service.upload_track(self.test_file, self.test_metadata)
        
        assert result.success is True
        self.mock_rate_limiter.record_upload.assert_called_once()
        
        # Reset mocks
        self.mock_rate_limiter.reset_mock()
        
        # Test 2: Failed upload should not record
        self.mock_soundcloud_client.upload_track.side_effect = Exception("Upload failed")
        
        result = self.upload_service.upload_track(self.test_file, self.test_metadata)
        
        assert result.success is False
        self.mock_rate_limiter.record_upload.assert_not_called()
    
    def test_title_default_applied_in_orchestration(self):
        """
        Test that title defaults are applied during orchestration.
        
        Validates: Requirements 3.3
        """
        # Configure mocks
        self.mock_file_validator.validate_file.return_value = ValidationResult(valid=True)
        self.mock_rate_limiter.can_upload.return_value = True
        self.mock_cookie_manager.get_cookies.return_value = self.test_cookies
        self.mock_cookie_manager.validate_cookies.return_value = True
        self.mock_soundcloud_client.upload_track.return_value = SoundCloudUploadResponse(
            track_url="https://soundcloud.com/user/track",
            track_id="12345",
            permalink="track"
        )
        
        # Create metadata without title
        metadata = TrackMetadata(
            title=None,
            filename="my_track.mp3"
        )
        
        # Execute upload
        result = self.upload_service.upload_track(self.test_file, metadata)
        
        # Verify result
        assert result.success is True
        
        # Verify that the metadata passed to SoundCloud client has title set
        call_args = self.mock_soundcloud_client.upload_track.call_args
        uploaded_metadata = call_args.kwargs['metadata']
        assert uploaded_metadata.title == "my_track"  # .mp3 extension removed
    
    def test_multiple_validation_failures_return_first_error(self):
        """Test that the first validation failure is returned"""
        # Configure mock to return validation failure
        self.mock_file_validator.validate_file.return_value = ValidationResult(
            valid=False,
            error="First validation error"
        )
        
        # Execute upload
        result = self.upload_service.upload_track(self.test_file, self.test_metadata)
        
        # Verify the first error is returned
        assert result.success is False
        assert result.error == "First validation error"
        
        # Verify subsequent checks were not performed
        self.mock_rate_limiter.can_upload.assert_not_called()
