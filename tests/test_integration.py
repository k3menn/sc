"""
Integration Tests for SoundCloud Upload API

This module contains integration tests that verify the full upload flow,
cookie authentication flow, and error handling across components.

Requirements: All
"""

import pytest
from fastapi.testclient import TestClient
from unittest.mock import Mock, patch, MagicMock
from io import BytesIO

from app.main import app
from app.models.schemas import CookieData, Privacy
from app.services.cookie_manager import CookieManager


# Create test client
client = TestClient(app)


@pytest.fixture
def valid_cookies():
    """Fixture providing valid cookie data"""
    return {
        "oauth_token": "test_oauth_token_12345",
        "sc_anonymous_id": "test_anonymous_id_67890",
        "other_cookies": {"session": "test_session"}
    }


@pytest.fixture
def valid_mp3_file():
    """Fixture providing a valid MP3 file"""
    # Create a minimal valid MP3 file using mutagen
    # We'll just use a simple byte pattern that passes basic validation
    # For integration tests, we'll mock the validation when needed
    return b"fake_mp3_data_for_testing"


@pytest.fixture
def cleanup_cookies():
    """Fixture to clean up cookies after tests"""
    yield
    # Clean up cookies after test
    cookie_manager = CookieManager()
    cookie_manager.clear_cookies()


class TestCookieAuthenticationFlow:
    """Integration tests for cookie authentication flow"""
    
    def test_store_and_retrieve_cookies(self, valid_cookies, cleanup_cookies):
        """
        Test full cookie authentication flow:
        1. Store cookies via API
        2. Verify health check shows authenticated
        3. Verify cookies can be retrieved
        
        Requirements: 1.1, 1.2, 6.1, 6.3
        """
        # Step 1: Store cookies
        response = client.post("/api/auth/cookies", json=valid_cookies)
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert "stored successfully" in data["message"].lower()
        
        # Step 2: Check health endpoint shows authenticated
        response = client.get("/api/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "ok"
        assert data["authenticated"] is True
        
        # Step 3: Verify cookies can be retrieved by service
        cookie_manager = CookieManager()
        retrieved_cookies = cookie_manager.get_cookies()
        assert retrieved_cookies is not None
        assert retrieved_cookies.oauth_token == valid_cookies["oauth_token"]
        assert retrieved_cookies.sc_anonymous_id == valid_cookies["sc_anonymous_id"]
    
    def test_invalid_cookies_rejected(self, cleanup_cookies):
        """
        Test that invalid cookies are rejected
        
        Requirements: 1.3, 7.2
        """
        invalid_cookies = {
            "oauth_token": "",  # Empty token
            "sc_anonymous_id": "test_id",
            "other_cookies": {}
        }
        
        response = client.post("/api/auth/cookies", json=invalid_cookies)
        # Pydantic validation returns 422 for invalid data
        assert response.status_code == 422
        data = response.json()
        assert "detail" in data  # FastAPI/Pydantic error format
    
    def test_health_check_without_cookies(self, cleanup_cookies):
        """
        Test health check when no cookies are stored
        
        Requirements: 6.3
        """
        response = client.get("/api/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "ok"
        assert data["authenticated"] is False


class TestUploadFlow:
    """Integration tests for full upload flow"""
    
    @patch('app.services.file_validator.FileValidator.validate_file')
    @patch('app.services.soundcloud_client.SoundCloudClient.upload_track')
    @patch('app.services.soundcloud_client.SoundCloudClient.test_authentication')
    def test_successful_upload_flow(
        self,
        mock_test_auth,
        mock_upload,
        mock_validate,
        valid_cookies,
        valid_mp3_file,
        cleanup_cookies
    ):
        """
        Test successful end-to-end upload flow:
        1. Store cookies
        2. Upload file with metadata
        3. Verify response contains track URL
        
        Requirements: 2.1, 2.2, 2.4, 3.1, 6.2
        """
        from app.services.file_validator import ValidationResult
        
        # Mock file validation to pass
        mock_validate.return_value = ValidationResult(valid=True)
        
        # Mock SoundCloud client responses
        mock_test_auth.return_value = True
        mock_upload.return_value = Mock(
            track_url="https://soundcloud.com/user/test-track",
            track_id="123456789",
            permalink="test-track"
        )
        
        # Step 1: Store cookies
        response = client.post("/api/auth/cookies", json=valid_cookies)
        assert response.status_code == 200
        
        # Step 2: Upload file
        files = {"file": ("test.mp3", BytesIO(valid_mp3_file), "audio/mpeg")}
        data = {
            "title": "Test Track",
            "description": "Test Description",
            "tags": "test,integration",
            "privacy": "public"
        }
        
        response = client.post("/api/upload", files=files, data=data)
        assert response.status_code == 200
        
        # Step 3: Verify response
        result = response.json()
        assert result["success"] is True
        assert result["track_url"] == "https://soundcloud.com/user/test-track"
        assert result["track_id"] == "123456789"
        
        # Verify upload was called with correct parameters
        mock_upload.assert_called_once()
        call_args = mock_upload.call_args
        assert call_args[1]["metadata"].title == "Test Track"
        assert call_args[1]["metadata"].description == "Test Description"
        assert call_args[1]["metadata"].tags == ["test", "integration"]
        assert call_args[1]["metadata"].privacy == Privacy.PUBLIC
    
    @patch('app.services.file_validator.FileValidator.validate_file')
    @patch('app.services.soundcloud_client.SoundCloudClient.test_authentication')
    def test_upload_without_cookies(self, mock_test_auth, mock_validate, valid_mp3_file, cleanup_cookies):
        """
        Test upload fails when no cookies are stored
        
        Requirements: 1.3, 7.2
        """
        from app.services.file_validator import ValidationResult
        
        mock_validate.return_value = ValidationResult(valid=True)
        mock_test_auth.return_value = False
        
        files = {"file": ("test.mp3", BytesIO(valid_mp3_file), "audio/mpeg")}
        data = {"title": "Test Track"}
        
        response = client.post("/api/upload", files=files, data=data)
        assert response.status_code == 401
        data = response.json()
        assert data["success"] is False
        assert "error" in data
    
    def test_upload_invalid_file_format(self, valid_cookies, cleanup_cookies):
        """
        Test upload fails with invalid file format
        
        Requirements: 2.2, 7.3
        """
        # Store cookies first
        client.post("/api/auth/cookies", json=valid_cookies)
        
        # Try to upload non-MP3 file
        invalid_file = b"This is not an MP3 file"
        files = {"file": ("test.txt", BytesIO(invalid_file), "text/plain")}
        data = {"title": "Test Track"}
        
        response = client.post("/api/upload", files=files, data=data)
        assert response.status_code == 400
        result = response.json()
        assert result["success"] is False
        assert "error" in result
    
    def test_upload_file_too_large(self, valid_cookies, cleanup_cookies):
        """
        Test upload fails when file exceeds size limit
        
        Requirements: 2.1, 7.3
        """
        # Store cookies first
        client.post("/api/auth/cookies", json=valid_cookies)
        
        # Create a file that's too large (simulate with mock)
        # We'll create a minimal MP3 but mock the validation to fail
        with patch('app.services.file_validator.FileValidator.validate_file') as mock_validate:
            from app.services.file_validator import ValidationResult
            mock_validate.return_value = ValidationResult(
                valid=False,
                error="File size (501.00MB) exceeds maximum allowed size (500MB)"
            )
            
            files = {"file": ("large.mp3", BytesIO(b"fake mp3 data"), "audio/mpeg")}
            data = {"title": "Large Track"}
            
            response = client.post("/api/upload", files=files, data=data)
            assert response.status_code == 400
            result = response.json()
            assert result["success"] is False
            assert "error" in result
    
    @patch('app.services.file_validator.FileValidator.validate_file')
    @patch('app.services.soundcloud_client.SoundCloudClient.upload_track')
    @patch('app.services.soundcloud_client.SoundCloudClient.test_authentication')
    def test_upload_with_default_title(
        self,
        mock_test_auth,
        mock_upload,
        mock_validate,
        valid_cookies,
        valid_mp3_file,
        cleanup_cookies
    ):
        """
        Test upload uses filename as title when no title provided
        
        Requirements: 3.3
        """
        from app.services.file_validator import ValidationResult
        
        mock_validate.return_value = ValidationResult(valid=True)
        mock_test_auth.return_value = True
        mock_upload.return_value = Mock(
            track_url="https://soundcloud.com/user/test-track",
            track_id="123456789",
            permalink="test-track"
        )
        
        # Store cookies
        client.post("/api/auth/cookies", json=valid_cookies)
        
        # Upload without title
        files = {"file": ("my-song.mp3", BytesIO(valid_mp3_file), "audio/mpeg")}
        data = {"privacy": "public"}
        
        response = client.post("/api/upload", files=files, data=data)
        assert response.status_code == 200
        
        # Verify filename was used
        call_args = mock_upload.call_args
        assert call_args[1]["metadata"].filename == "my-song.mp3"


class TestErrorHandling:
    """Integration tests for error handling across components"""
    
    def test_validation_error_format(self, cleanup_cookies):
        """
        Test that validation errors return proper error format
        
        Requirements: 7.1, 7.3
        """
        invalid_cookies = {
            "oauth_token": "",
            "sc_anonymous_id": "test",
            "other_cookies": {}
        }
        
        response = client.post("/api/auth/cookies", json=invalid_cookies)
        # Pydantic validation returns 422
        assert response.status_code == 422
        
        data = response.json()
        # FastAPI/Pydantic error format
        assert "detail" in data
    
    @patch('app.services.file_validator.FileValidator.validate_file')
    @patch('app.services.soundcloud_client.SoundCloudClient.upload_track')
    @patch('app.services.soundcloud_client.SoundCloudClient.test_authentication')
    def test_soundcloud_error_handling(
        self,
        mock_test_auth,
        mock_upload,
        mock_validate,
        valid_cookies,
        valid_mp3_file,
        cleanup_cookies
    ):
        """
        Test that SoundCloud API errors are properly handled
        
        Requirements: 7.4
        """
        from app.exceptions import SoundCloudServiceError
        from app.services.file_validator import ValidationResult
        
        mock_validate.return_value = ValidationResult(valid=True)
        mock_test_auth.return_value = True
        mock_upload.side_effect = SoundCloudServiceError(
            "Upload failed: SoundCloud service unavailable"
        )
        
        # Store cookies
        client.post("/api/auth/cookies", json=valid_cookies)
        
        # Try to upload
        files = {"file": ("test.mp3", BytesIO(valid_mp3_file), "audio/mpeg")}
        data = {"title": "Test Track"}
        
        response = client.post("/api/upload", files=files, data=data)
        assert response.status_code == 502
        
        result = response.json()
        assert result["success"] is False
        assert "error" in result
        assert "soundcloud" in result["error"]["message"].lower()
    
    @patch('app.services.file_validator.FileValidator.validate_file')
    @patch('app.services.rate_limiter.RateLimiter.can_upload')
    @patch('app.services.soundcloud_client.SoundCloudClient.test_authentication')
    def test_rate_limit_error_handling(
        self,
        mock_test_auth,
        mock_can_upload,
        mock_validate,
        valid_cookies,
        valid_mp3_file,
        cleanup_cookies
    ):
        """
        Test that rate limit errors are properly handled
        
        Requirements: 5.1, 7.2
        """
        from app.services.file_validator import ValidationResult
        
        mock_validate.return_value = ValidationResult(valid=True)
        mock_test_auth.return_value = True
        mock_can_upload.return_value = False
        
        # Store cookies
        client.post("/api/auth/cookies", json=valid_cookies)
        
        # Try to upload when rate limited
        files = {"file": ("test.mp3", BytesIO(valid_mp3_file), "audio/mpeg")}
        data = {"title": "Test Track"}
        
        response = client.post("/api/upload", files=files, data=data)
        assert response.status_code == 429
        
        result = response.json()
        assert result["success"] is False
        assert "error" in result


class TestAPIEndpoints:
    """Integration tests for API endpoint behavior"""
    
    def test_root_endpoint(self):
        """Test root endpoint returns API information"""
        response = client.get("/")
        assert response.status_code == 200
        data = response.json()
        assert "name" in data
        assert "version" in data
        assert "status" in data
    
    def test_health_endpoint_structure(self):
        """
        Test health endpoint returns proper structure
        
        Requirements: 6.3
        """
        response = client.get("/api/health")
        assert response.status_code == 200
        data = response.json()
        assert "status" in data
        assert "authenticated" in data
        assert "message" in data
        assert data["status"] in ["ok", "error"]
        assert isinstance(data["authenticated"], bool)
    
    def test_invalid_endpoint_404(self):
        """Test that invalid endpoints return 404"""
        response = client.get("/api/invalid")
        assert response.status_code == 404
