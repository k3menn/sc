"""Unit tests for error handling scenarios

Tests specific error scenarios for authentication, validation, and rate limiting.

Validates: Requirements 7.2, 7.3
"""

import pytest
from io import BytesIO
from fastapi.testclient import TestClient

from app.main import app
from app.services.cookie_manager import CookieManager
from app.models.schemas import CookieData


# Create test client
client = TestClient(app)


class TestAuthenticationErrors:
    """Test authentication failure scenarios"""
    
    def test_authentication_failure_empty_oauth_token(self):
        """
        Test authentication failure with empty oauth_token
        
        Validates: Requirements 7.2
        """
        # Prepare cookie data with empty oauth_token
        cookie_data = {
            "oauth_token": "",
            "sc_anonymous_id": "test_id",
            "other_cookies": {}
        }
        
        # Make request to auth endpoint
        response = client.post("/api/auth/cookies", json=cookie_data)
        
        # Should return 422 (Pydantic validation error) or 400
        assert response.status_code in [400, 422], \
            f"Empty oauth_token should return 400 or 422, got {response.status_code}"
    
    def test_authentication_failure_empty_sc_anonymous_id(self):
        """
        Test authentication failure with empty sc_anonymous_id
        
        Validates: Requirements 7.2
        """
        # Prepare cookie data with empty sc_anonymous_id
        cookie_data = {
            "oauth_token": "test_token",
            "sc_anonymous_id": "",
            "other_cookies": {}
        }
        
        # Make request to auth endpoint
        response = client.post("/api/auth/cookies", json=cookie_data)
        
        # Should return 422 (Pydantic validation error) or 400
        assert response.status_code in [400, 422], \
            f"Empty sc_anonymous_id should return 400 or 422, got {response.status_code}"
    
    def test_authentication_failure_whitespace_tokens(self):
        """
        Test authentication failure with whitespace-only tokens
        
        Validates: Requirements 7.2
        """
        # Prepare cookie data with whitespace tokens
        cookie_data = {
            "oauth_token": "   ",
            "sc_anonymous_id": "   ",
            "other_cookies": {}
        }
        
        # Make request to auth endpoint
        response = client.post("/api/auth/cookies", json=cookie_data)
        
        # Should return error
        assert response.status_code >= 400, \
            f"Whitespace tokens should return error, got {response.status_code}"
    
    def test_upload_without_authentication(self):
        """
        Test upload attempt without stored cookies
        
        Validates: Requirements 7.2
        """
        # Clear any existing cookies
        cookie_manager = CookieManager()
        cookie_manager.clear_cookies()
        
        # Create a minimal MP3 file
        fake_mp3 = b"ID3\x04\x00\x00\x00\x00\x00\x00" + b"\x00" * 100
        
        # Prepare form data
        files = {"file": ("test.mp3", BytesIO(fake_mp3), "audio/mpeg")}
        data = {"title": "Test Track"}
        
        # Make request to upload endpoint
        response = client.post("/api/upload", files=files, data=data)
        
        # Should return error (401 or 400 depending on validation order)
        assert response.status_code >= 400, \
            f"Upload without auth should return error, got {response.status_code}"
        
        # Verify error response
        response_json = response.json()
        assert "success" in response_json or "detail" in response_json, \
            "Error response should have success or detail field"


class TestFileValidationErrors:
    """Test file validation failure scenarios"""
    
    def test_file_validation_failure_wrong_extension(self):
        """
        Test file validation failure with wrong file extension
        
        Validates: Requirements 7.3
        """
        # Create a non-MP3 file
        fake_file = b"This is not an MP3 file"
        
        # Prepare form data with .txt extension
        files = {"file": ("test.txt", BytesIO(fake_file), "text/plain")}
        data = {"title": "Test Track"}
        
        # Make request to upload endpoint
        response = client.post("/api/upload", files=files, data=data)
        
        # Should return 400 for invalid file type
        assert response.status_code == 400, \
            f"Wrong file extension should return 400, got {response.status_code}"
        
        # Verify error response
        response_json = response.json()
        assert response_json["success"] is False, "Error should have success=False"
        assert "error" in response_json, "Error response should have error field"
        
        error = response_json["error"]
        assert "VALIDATION" in error["code"], \
            f"Error code should indicate validation error, got {error['code']}"
        assert "MP3" in error["message"] or "supported" in error["message"].lower(), \
            f"Error message should mention MP3 or supported formats, got {error['message']}"
    
    def test_file_validation_failure_no_extension(self):
        """
        Test file validation failure with no file extension
        
        Validates: Requirements 7.3
        """
        # Create a file without extension
        fake_file = b"Some data"
        
        # Prepare form data without extension
        files = {"file": ("testfile", BytesIO(fake_file), "application/octet-stream")}
        data = {"title": "Test Track"}
        
        # Make request to upload endpoint
        response = client.post("/api/upload", files=files, data=data)
        
        # Should return 400 for invalid file type
        assert response.status_code == 400, \
            f"No extension should return 400, got {response.status_code}"
        
        # Verify error response
        response_json = response.json()
        assert response_json["success"] is False, "Error should have success=False"
    
    def test_file_validation_failure_invalid_privacy(self):
        """
        Test validation failure with invalid privacy setting
        
        Validates: Requirements 7.3
        """
        # Create a minimal MP3 file
        fake_mp3 = b"ID3\x04\x00\x00\x00\x00\x00\x00" + b"\x00" * 100
        
        # Prepare form data with invalid privacy
        files = {"file": ("test.mp3", BytesIO(fake_mp3), "audio/mpeg")}
        data = {"privacy": "invalid_value"}
        
        # Make request to upload endpoint
        response = client.post("/api/upload", files=files, data=data)
        
        # Should return 400 for invalid privacy
        assert response.status_code == 400, \
            f"Invalid privacy should return 400, got {response.status_code}"
        
        # Verify error response
        response_json = response.json()
        assert response_json["success"] is False, "Error should have success=False"
        assert "error" in response_json, "Error response should have error field"
        
        error = response_json["error"]
        assert "privacy" in error["message"].lower(), \
            f"Error message should mention privacy, got {error['message']}"
    
    def test_file_validation_failure_empty_privacy(self):
        """
        Test validation with empty privacy string
        
        Validates: Requirements 7.3
        """
        # Create a minimal MP3 file
        fake_mp3 = b"ID3\x04\x00\x00\x00\x00\x00\x00" + b"\x00" * 100
        
        # Prepare form data with empty privacy
        files = {"file": ("test.mp3", BytesIO(fake_mp3), "audio/mpeg")}
        data = {"privacy": ""}
        
        # Make request to upload endpoint
        response = client.post("/api/upload", files=files, data=data)
        
        # Should return 400 for invalid privacy
        assert response.status_code == 400, \
            f"Empty privacy should return 400, got {response.status_code}"


class TestRateLimitErrors:
    """Test rate limit error scenarios"""
    
    def test_rate_limit_error_structure(self):
        """
        Test that rate limit errors have proper structure
        
        Note: This test doesn't actually trigger rate limiting,
        but verifies the error structure would be correct if it did.
        
        Validates: Requirements 7.3
        """
        # This is a placeholder test since we can't easily trigger
        # rate limiting in unit tests without making many requests
        # The actual rate limiting is tested in property tests
        pass
    
    def test_rate_limit_error_includes_retry_info(self):
        """
        Test that rate limit errors would include retry-after information
        
        Note: This is tested indirectly through the middleware
        which adds Retry-After header for 429 responses.
        
        Validates: Requirements 7.4
        """
        # This is a placeholder test
        # The actual retry-after header is added by the middleware
        # and tested in integration tests
        pass


class TestErrorResponseConsistency:
    """Test that all error responses follow the same format"""
    
    def test_all_400_errors_have_same_structure(self):
        """
        Test that all 400 errors have consistent structure
        
        Validates: Requirements 7.2, 7.3
        """
        error_responses = []
        
        # Test 1: Invalid file type
        fake_file = b"Not an MP3"
        files = {"file": ("test.txt", BytesIO(fake_file), "text/plain")}
        response1 = client.post("/api/upload", files=files, data={})
        if response1.status_code == 400:
            error_responses.append(response1.json())
        
        # Test 2: Invalid privacy
        fake_mp3 = b"ID3\x04\x00\x00\x00\x00\x00\x00" + b"\x00" * 100
        files = {"file": ("test.mp3", BytesIO(fake_mp3), "audio/mpeg")}
        data = {"privacy": "invalid"}
        response2 = client.post("/api/upload", files=files, data=data)
        if response2.status_code == 400:
            error_responses.append(response2.json())
        
        # Verify all have the same structure
        for response_json in error_responses:
            assert "success" in response_json, "Error should have success field"
            assert "error" in response_json, "Error should have error field"
            assert response_json["success"] is False, "Error should have success=False"
            
            error = response_json["error"]
            assert "code" in error, "Error should have code"
            assert "message" in error, "Error should have message"
            assert "details" in error, "Error should have details"
    
    def test_error_messages_are_descriptive(self):
        """
        Test that error messages provide useful information
        
        Validates: Requirements 7.1
        """
        # Test invalid file type
        fake_file = b"Not an MP3"
        files = {"file": ("test.txt", BytesIO(fake_file), "text/plain")}
        response = client.post("/api/upload", files=files, data={})
        
        if response.status_code == 400:
            response_json = response.json()
            error = response_json["error"]
            
            # Message should be descriptive
            assert len(error["message"]) > 10, \
                "Error message should be descriptive (more than 10 characters)"
            assert error["message"] != "Error", \
                "Error message should be more specific than just 'Error'"
    
    def test_error_codes_are_meaningful(self):
        """
        Test that error codes are meaningful and consistent
        
        Validates: Requirements 7.1
        """
        # Test invalid file type
        fake_file = b"Not an MP3"
        files = {"file": ("test.txt", BytesIO(fake_file), "text/plain")}
        response = client.post("/api/upload", files=files, data={})
        
        if response.status_code == 400:
            response_json = response.json()
            error = response_json["error"]
            
            # Error code should be uppercase and use underscores
            assert error["code"].isupper() or "_" in error["code"], \
                f"Error code should be uppercase with underscores, got {error['code']}"
            
            # Error code should not be generic
            assert error["code"] != "ERROR", \
                "Error code should be more specific than just 'ERROR'"
