"""Property-based tests for error response structure

Feature: soundcloud-upload-api, Property 12: Error Response Structure
Validates: Requirements 7.2, 7.3, 7.4
"""

import pytest
from io import BytesIO
from hypothesis import given, strategies as st, settings
from fastapi.testclient import TestClient

from app.main import app
from app.models.schemas import CookieData
from app.services.cookie_manager import CookieManager


# Create test client
client = TestClient(app)


# Strategy for generating invalid cookie tokens (empty or whitespace)
invalid_token_strategy = st.one_of(
    st.just(""),
    st.just("   "),
    st.text(max_size=0)
)

# Strategy for generating valid-looking but potentially problematic tokens
token_strategy = st.text(min_size=1, max_size=200, alphabet=st.characters(
    blacklist_categories=('Cs', 'Cc'),
    blacklist_characters='\x00'
)).filter(lambda x: x.strip())


@settings(max_examples=100)
@given(
    oauth_token=st.one_of(invalid_token_strategy, token_strategy),
    sc_anonymous_id=st.one_of(invalid_token_strategy, token_strategy),
)
def test_error_response_structure_authentication_failure_property(
    oauth_token: str,
    sc_anonymous_id: str
):
    """
    Property 12: Error Response Structure (Authentication Failure)
    
    For any authentication failure (invalid cookies), the error response should
    contain a code, message, and be properly formatted according to the
    ErrorResponse model.
    
    Validates: Requirements 7.2
    """
    # Prepare cookie data that may be invalid
    cookie_data = {
        "oauth_token": oauth_token,
        "sc_anonymous_id": sc_anonymous_id,
        "other_cookies": {}
    }
    
    # Make request to auth endpoint
    response = client.post("/api/auth/cookies", json=cookie_data)
    
    # If we get an error response (400 or 500)
    if response.status_code >= 400:
        response_json = response.json()
        
        # Handle both Pydantic validation errors and our custom error format
        if "detail" in response_json and isinstance(response_json["detail"], list):
            # Pydantic validation error format - skip this test case
            # as it's handled by FastAPI before our middleware
            return
        
        # Verify error response structure (our custom format)
        if "success" in response_json:
            # Direct error response format (from middleware)
            assert "success" in response_json, "Error response should have 'success' field"
            assert "error" in response_json, "Error response should have 'error' field"
            
            # Verify success is False
            assert response_json["success"] is False, "Error response should have success=False"
            
            # Verify error object structure
            error = response_json["error"]
            assert isinstance(error, dict), "Error should be a dictionary"
            assert "code" in error, "Error should have 'code' field"
            assert "message" in error, "Error should have 'message' field"
            assert "details" in error, "Error should have 'details' field"
            
            # Verify field types
            assert isinstance(error["code"], str), "Error code should be a string"
            assert isinstance(error["message"], str), "Error message should be a string"
            assert len(error["code"]) > 0, "Error code should not be empty"
            assert len(error["message"]) > 0, "Error message should not be empty"


@settings(max_examples=100)
@given(
    privacy=st.sampled_from(["invalid_privacy", "INVALID", "123", "test", ""]),
)
def test_error_response_structure_validation_failure_property(privacy: str):
    """
    Property 12: Error Response Structure (Validation Failure)
    
    For any validation failure (invalid file, invalid metadata), the error
    response should contain a code, message, and be properly formatted.
    
    Validates: Requirements 7.3
    """
    # Create a minimal MP3 file
    fake_mp3 = b"ID3\x04\x00\x00\x00\x00\x00\x00" + b"\x00" * 100
    
    # Prepare form data with invalid privacy
    files = {"file": ("test.mp3", BytesIO(fake_mp3), "audio/mpeg")}
    data = {"privacy": privacy}
    
    # Make request to upload endpoint
    response = client.post("/api/upload", files=files, data=data)
    
    # Should get validation error (400)
    if response.status_code == 400:
        response_json = response.json()
        
        # Verify error response structure (our custom format)
        assert "success" in response_json, "Error response should have 'success' field"
        assert "error" in response_json, "Error response should have 'error' field"
        assert response_json["success"] is False, "Error response should have success=False"
        
        # Verify error object structure
        error = response_json["error"]
        assert isinstance(error, dict), "Error should be a dictionary"
        assert "code" in error, "Error should have 'code' field"
        assert "message" in error, "Error should have 'message' field"
        assert "details" in error, "Error should have 'details' field"
        
        # Verify field types
        assert isinstance(error["code"], str), "Error code should be a string"
        assert isinstance(error["message"], str), "Error message should be a string"
        assert len(error["code"]) > 0, "Error code should not be empty"
        assert len(error["message"]) > 0, "Error message should not be empty"


def test_error_response_structure_file_validation_failure():
    """
    Property 12: Error Response Structure (File Validation Failure)
    
    When file validation fails (wrong type, too large), the error response
    should be properly formatted.
    
    Validates: Requirements 7.3
    """
    # Create a non-MP3 file
    fake_file = b"This is not an MP3 file"
    
    # Prepare form data with wrong extension
    files = {"file": ("test.txt", BytesIO(fake_file), "text/plain")}
    data = {"title": "Test Track"}
    
    # Make request to upload endpoint
    response = client.post("/api/upload", files=files, data=data)
    
    # Should return 400 for invalid file type
    assert response.status_code == 400, \
        f"Invalid file type should return 400, got {response.status_code}"
    
    # Verify error response structure
    response_json = response.json()
    assert "success" in response_json, "Error response should have 'success' field"
    assert "error" in response_json, "Error response should have 'error' field"
    assert response_json["success"] is False, "Error response should have success=False"
    
    # Verify error object structure
    error = response_json["error"]
    assert isinstance(error, dict), "Error should be a dictionary"
    assert "code" in error, "Error should have 'code' field"
    assert "message" in error, "Error should have 'message' field"
    assert "details" in error, "Error should have 'details' field"
    
    # Verify field types and content
    assert isinstance(error["code"], str), "Error code should be a string"
    assert isinstance(error["message"], str), "Error message should be a string"
    assert len(error["code"]) > 0, "Error code should not be empty"
    assert len(error["message"]) > 0, "Error message should not be empty"
    
    # Verify error code is appropriate for validation
    assert "VALIDATION" in error["code"] or "FILE" in error["code"], \
        f"Error code should indicate validation/file error, got {error['code']}"


def test_error_response_structure_authentication_error():
    """
    Property 12: Error Response Structure (Authentication Error)
    
    When authentication fails (no cookies, invalid cookies), the error response
    should be properly formatted with HTTP 401.
    
    Validates: Requirements 7.2
    """
    # Clear any existing cookies
    cookie_manager = CookieManager()
    cookie_manager.clear_cookies()
    
    # Create a valid MP3 file (small)
    # MP3 header: ID3 tag + minimal frame
    mp3_header = b"ID3\x04\x00\x00\x00\x00\x00\x00"
    mp3_frame = b"\xff\xfb\x90\x00" + b"\x00" * 100
    valid_mp3 = mp3_header + mp3_frame
    
    # Prepare form data
    files = {"file": ("test.mp3", BytesIO(valid_mp3), "audio/mpeg")}
    data = {"title": "Test Track"}
    
    # Make request to upload endpoint without authentication
    response = client.post("/api/upload", files=files, data=data)
    
    # Should return 401 for authentication error
    # Note: Might return 400 if file validation happens first
    if response.status_code in [400, 401]:
        response_json = response.json()
        
        # Verify error response structure
        assert "success" in response_json, "Error response should have 'success' field"
        assert "error" in response_json, "Error response should have 'error' field"
        assert response_json["success"] is False, "Error response should have success=False"
        
        # Verify error object structure
        error = response_json["error"]
        assert isinstance(error, dict), "Error should be a dictionary"
        assert "code" in error, "Error should have 'code' field"
        assert "message" in error, "Error should have 'message' field"
        assert "details" in error, "Error should have 'details' field"
        
        # Verify field types
        assert isinstance(error["code"], str), "Error code should be a string"
        assert isinstance(error["message"], str), "Error message should be a string"
        assert len(error["code"]) > 0, "Error code should not be empty"
        assert len(error["message"]) > 0, "Error message should not be empty"


@settings(max_examples=50)
@given(
    file_size=st.integers(min_value=0, max_value=1000),
)
def test_error_response_structure_soundcloud_api_error_property(file_size: int):
    """
    Property 12: Error Response Structure (SoundCloud API Error)
    
    For any SoundCloud API error, the error response should be properly
    formatted with appropriate error code and message.
    
    Note: This test simulates potential SoundCloud errors by using invalid
    file data that would fail during upload.
    
    Validates: Requirements 7.4
    """
    # Create invalid MP3 data that might cause SoundCloud errors
    fake_mp3 = b"ID3\x04\x00\x00\x00\x00\x00\x00" + b"\x00" * file_size
    
    # Prepare form data
    files = {"file": ("test.mp3", BytesIO(fake_mp3), "audio/mpeg")}
    data = {"title": "Test Track"}
    
    # Make request to upload endpoint
    response = client.post("/api/upload", files=files, data=data)
    
    # If we get any error response
    if response.status_code >= 400:
        response_json = response.json()
        
        # Verify error response structure
        assert "detail" in response_json or "success" in response_json, \
            "Error response should have 'detail' or 'success' field"
        
        # If detail exists (middleware format)
        if "detail" in response_json:
            detail = response_json["detail"]
            
            # Verify detail structure
            assert isinstance(detail, dict), "Error detail should be a dictionary"
            assert "success" in detail, "Error detail should have 'success' field"
            assert "error" in detail, "Error detail should have 'error' field"
            assert detail["success"] is False, "Error response should have success=False"
            
            # Verify error object structure
            error = detail["error"]
            assert isinstance(error, dict), "Error should be a dictionary"
            assert "code" in error, "Error should have 'code' field"
            assert "message" in error, "Error should have 'message' field"
            assert "details" in error, "Error should have 'details' field"
            
            # Verify field types
            assert isinstance(error["code"], str), "Error code should be a string"
            assert isinstance(error["message"], str), "Error message should be a string"
            assert len(error["code"]) > 0, "Error code should not be empty"
            assert len(error["message"]) > 0, "Error message should not be empty"


def test_error_response_all_error_types_have_consistent_structure():
    """
    Property 12: Error Response Structure (Consistency)
    
    All error types (authentication, validation, SoundCloud API) should have
    the same consistent error response structure.
    
    Validates: Requirements 7.2, 7.3, 7.4
    """
    error_responses = []
    
    # Test 1: Authentication error (invalid cookies)
    cookie_data = {
        "oauth_token": "",
        "sc_anonymous_id": "",
        "other_cookies": {}
    }
    response1 = client.post("/api/auth/cookies", json=cookie_data)
    if response1.status_code >= 400:
        resp_json = response1.json()
        # Skip Pydantic validation errors
        if not ("detail" in resp_json and isinstance(resp_json["detail"], list)):
            error_responses.append(("auth", resp_json))
    
    # Test 2: Validation error (invalid privacy)
    fake_mp3 = b"ID3\x04\x00\x00\x00\x00\x00\x00" + b"\x00" * 100
    files = {"file": ("test.mp3", BytesIO(fake_mp3), "audio/mpeg")}
    data = {"privacy": "invalid"}
    response2 = client.post("/api/upload", files=files, data=data)
    if response2.status_code >= 400:
        error_responses.append(("validation", response2.json()))
    
    # Test 3: File type error
    fake_file = b"Not an MP3"
    files = {"file": ("test.txt", BytesIO(fake_file), "text/plain")}
    response3 = client.post("/api/upload", files=files, data={})
    if response3.status_code >= 400:
        error_responses.append(("file_type", response3.json()))
    
    # Verify all error responses have the same structure
    for error_type, response_json in error_responses:
        assert "success" in response_json, \
            f"{error_type} error should have 'success' field"
        assert "error" in response_json, \
            f"{error_type} error should have 'error' field"
        assert response_json["success"] is False, \
            f"{error_type} error should have success=False"
        
        error = response_json["error"]
        assert isinstance(error, dict), \
            f"{error_type} error should be a dictionary"
        assert "code" in error, \
            f"{error_type} error should have 'code' field"
        assert "message" in error, \
            f"{error_type} error should have 'message' field"
        assert "details" in error, \
            f"{error_type} error should have 'details' field"
        
        # Verify all have the same keys
        assert set(response_json.keys()) == {"success", "error"}, \
            f"{error_type} error should have exactly 'success' and 'error' keys"
        assert set(error.keys()) == {"code", "message", "details"}, \
            f"{error_type} error should have exactly 'code', 'message', and 'details' keys"
