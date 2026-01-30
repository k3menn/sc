"""Property-based tests for REST API endpoints

Feature: soundcloud-upload-api, Property 10: JSON Response Format
Feature: soundcloud-upload-api, Property 11: HTTP Status Code Correctness
Validates: Requirements 6.4, 6.5, 7.1, 7.2, 7.3
"""

import pytest
import json
import tempfile
import os
from io import BytesIO
from hypothesis import given, strategies as st, settings
from fastapi.testclient import TestClient

from app.main import app
from app.models.schemas import CookieData
from app.services.cookie_manager import CookieManager


# Create test client
client = TestClient(app)


# Strategy for generating valid cookie tokens
token_strategy = st.text(min_size=1, max_size=200, alphabet=st.characters(
    blacklist_categories=('Cs', 'Cc'),
    blacklist_characters='\x00'
)).filter(lambda x: x.strip())

# Strategy for generating cookie dictionaries
cookie_dict_strategy = st.dictionaries(
    keys=st.text(min_size=1, max_size=50, alphabet=st.characters(
        whitelist_categories=('L', 'N'),
    )),
    values=st.text(min_size=0, max_size=100),
    min_size=0,
    max_size=10
)


@settings(max_examples=100)
@given(
    oauth_token=token_strategy,
    sc_anonymous_id=token_strategy,
    other_cookies=cookie_dict_strategy
)
def test_json_response_format_auth_endpoint_property(
    oauth_token: str,
    sc_anonymous_id: str,
    other_cookies: dict[str, str]
):
    """
    Property 10: JSON Response Format (Authentication Endpoint)
    
    For any API request to the authentication endpoint (successful or failed),
    the response should be valid JSON and parseable.
    
    Validates: Requirements 6.4, 7.1
    """
    # Prepare cookie data
    cookie_data = {
        "oauth_token": oauth_token,
        "sc_anonymous_id": sc_anonymous_id,
        "other_cookies": other_cookies
    }
    
    # Make request to auth endpoint
    response = client.post("/api/auth/cookies", json=cookie_data)
    
    # Verify response is valid JSON
    try:
        response_json = response.json()
        assert isinstance(response_json, dict), "Response should be a JSON object"
    except json.JSONDecodeError:
        pytest.fail(f"Response is not valid JSON: {response.text}")
    
    # Verify response has expected structure
    assert "success" in response_json or "detail" in response_json, \
        "Response should have 'success' or 'detail' field"
    
    # If successful, verify success response structure
    if response.status_code == 200:
        assert "success" in response_json, "Success response should have 'success' field"
        assert "message" in response_json, "Success response should have 'message' field"
        assert isinstance(response_json["success"], bool), "'success' should be boolean"
        assert isinstance(response_json["message"], str), "'message' should be string"
    
    # If error, verify error response structure
    if response.status_code >= 400:
        # Check for our custom error format (from middleware)
        if "success" in response_json:
            assert response_json["success"] is False, "Error should have success=False"
            assert "error" in response_json, "Error should have error field"
        # Or Pydantic validation error format
        elif "detail" in response_json:
            detail = response_json["detail"]
            # Could be list (Pydantic) or dict (our format)
            if isinstance(detail, dict):
                assert "success" in detail, "Error detail should have 'success' field"
                assert "error" in detail, "Error detail should have 'error' field"
                assert detail["success"] is False, "Error response success should be False"


def test_json_response_format_health_endpoint():
    """
    Property 10: JSON Response Format (Health Endpoint)
    
    The health check endpoint should always return valid JSON.
    
    Validates: Requirements 6.4, 7.1
    """
    # Make request to health endpoint
    response = client.get("/api/health")
    
    # Verify response is valid JSON
    try:
        response_json = response.json()
        assert isinstance(response_json, dict), "Response should be a JSON object"
    except json.JSONDecodeError:
        pytest.fail(f"Response is not valid JSON: {response.text}")
    
    # Verify response has expected structure
    assert "status" in response_json, "Health response should have 'status' field"
    assert "authenticated" in response_json, "Health response should have 'authenticated' field"
    assert "message" in response_json, "Health response should have 'message' field"
    
    # Verify field types
    assert isinstance(response_json["status"], str), "'status' should be string"
    assert isinstance(response_json["authenticated"], bool), "'authenticated' should be boolean"
    assert isinstance(response_json["message"], str), "'message' should be string"


@settings(max_examples=100)
@given(
    title=st.one_of(st.none(), st.text(min_size=0, max_size=100)),
    description=st.one_of(st.none(), st.text(min_size=0, max_size=200)),
    privacy=st.sampled_from(["public", "private", "unlisted", "invalid"])
)
def test_json_response_format_upload_endpoint_property(
    title: str,
    description: str,
    privacy: str
):
    """
    Property 10: JSON Response Format (Upload Endpoint)
    
    For any API request to the upload endpoint (successful or failed),
    the response should be valid JSON and parseable.
    
    Validates: Requirements 6.4, 7.1
    """
    # Create a minimal MP3 file (just headers, not a real MP3)
    # This will fail validation but should still return valid JSON
    fake_mp3 = b"ID3\x04\x00\x00\x00\x00\x00\x00" + b"\x00" * 100
    
    # Prepare form data
    files = {"file": ("test.mp3", BytesIO(fake_mp3), "audio/mpeg")}
    data = {}
    
    if title is not None:
        data["title"] = title
    if description is not None:
        data["description"] = description
    if privacy is not None:
        data["privacy"] = privacy
    
    # Make request to upload endpoint
    response = client.post("/api/upload", files=files, data=data)
    
    # Verify response is valid JSON
    try:
        response_json = response.json()
        assert isinstance(response_json, dict), "Response should be a JSON object"
    except json.JSONDecodeError:
        pytest.fail(f"Response is not valid JSON: {response.text}")
    
    # Verify response has expected structure
    assert "success" in response_json or "detail" in response_json, \
        "Response should have 'success' or 'detail' field"
    
    # If successful, verify success response structure
    if response.status_code == 200:
        assert "success" in response_json, "Success response should have 'success' field"
        assert isinstance(response_json["success"], bool), "'success' should be boolean"
    
    # If error, verify error response structure
    if response.status_code >= 400:
        # Check for our custom error format (from middleware)
        if "success" in response_json:
            assert response_json["success"] is False, "Error should have success=False"
            assert "error" in response_json, "Error should have error field"
        # Or Pydantic validation error format
        elif "detail" in response_json:
            detail = response_json["detail"]
            # Could be list (Pydantic) or dict (our format)
            if isinstance(detail, dict):
                assert "success" in detail, "Error detail should have 'success' field"
                assert "error" in detail, "Error detail should have 'error' field"
                assert detail["success"] is False, "Error response success should be False"


@settings(max_examples=100)
@given(
    oauth_token=token_strategy,
    sc_anonymous_id=token_strategy,
    other_cookies=cookie_dict_strategy
)
def test_http_status_code_correctness_auth_property(
    oauth_token: str,
    sc_anonymous_id: str,
    other_cookies: dict[str, str]
):
    """
    Property 11: HTTP Status Code Correctness (Authentication)
    
    For any API request to the authentication endpoint, the HTTP status code
    should match the outcome: 200 for success, 400 for validation errors.
    
    Validates: Requirements 6.5, 7.2
    """
    # Prepare cookie data
    cookie_data = {
        "oauth_token": oauth_token,
        "sc_anonymous_id": sc_anonymous_id,
        "other_cookies": other_cookies
    }
    
    # Make request to auth endpoint
    response = client.post("/api/auth/cookies", json=cookie_data)
    
    # Verify status code is appropriate
    assert response.status_code in [200, 400, 500], \
        f"Status code should be 200, 400, or 500, got {response.status_code}"
    
    # Parse response
    response_json = response.json()
    
    # If status is 200, response should indicate success
    if response.status_code == 200:
        assert response_json.get("success") is True, \
            "200 status should have success=True"
    
    # If status is 400, response should indicate validation error
    if response.status_code == 400:
        assert "detail" in response_json, "400 status should have error detail"
        detail = response_json["detail"]
        assert detail.get("success") is False, "400 status should have success=False"
        assert "error" in detail, "400 status should have error object"
    
    # If status is 500, response should indicate server error
    if response.status_code == 500:
        assert "detail" in response_json, "500 status should have error detail"
        detail = response_json["detail"]
        assert detail.get("success") is False, "500 status should have success=False"


def test_http_status_code_correctness_health():
    """
    Property 11: HTTP Status Code Correctness (Health Check)
    
    The health check endpoint should always return 200 OK.
    
    Validates: Requirements 6.5
    """
    # Make request to health endpoint
    response = client.get("/api/health")
    
    # Verify status code is 200
    assert response.status_code == 200, \
        f"Health endpoint should return 200, got {response.status_code}"
    
    # Verify response indicates status
    response_json = response.json()
    assert "status" in response_json, "Health response should have 'status' field"


@settings(max_examples=50)
@given(
    privacy=st.sampled_from(["public", "private", "unlisted", "invalid", ""])
)
def test_http_status_code_correctness_upload_property(privacy: str):
    """
    Property 11: HTTP Status Code Correctness (Upload)
    
    For any API request to the upload endpoint, the HTTP status code should
    match the outcome: 200 for success, 400 for validation errors,
    401 for authentication errors.
    
    Validates: Requirements 6.5, 7.2, 7.3
    """
    # Create a minimal MP3 file
    fake_mp3 = b"ID3\x04\x00\x00\x00\x00\x00\x00" + b"\x00" * 100
    
    # Prepare form data
    files = {"file": ("test.mp3", BytesIO(fake_mp3), "audio/mpeg")}
    data = {"privacy": privacy} if privacy else {}
    
    # Make request to upload endpoint
    response = client.post("/api/upload", files=files, data=data)
    
    # Verify status code is appropriate
    assert response.status_code in [200, 400, 401, 429, 500], \
        f"Status code should be 200, 400, 401, 429, or 500, got {response.status_code}"
    
    # Parse response
    response_json = response.json()
    
    # If status is 200, response should indicate success
    if response.status_code == 200:
        assert response_json.get("success") is True, \
            "200 status should have success=True"
    
    # If status is 400, response should indicate validation error
    if response.status_code == 400:
        # Check for our custom error format (from middleware)
        if "success" in response_json:
            assert response_json["success"] is False, "400 status should have success=False"
            assert "error" in response_json, "400 status should have error object"
            error = response_json["error"]
            assert "code" in error, "Error should have code"
            assert "message" in error, "Error should have message"
        # Or Pydantic/FastAPI validation error format
        elif "detail" in response_json:
            detail = response_json["detail"]
            if isinstance(detail, dict):
                assert detail.get("success") is False, "400 status should have success=False"
                assert "error" in detail, "400 status should have error object"
    
    # If status is 401, response should indicate authentication error
    if response.status_code == 401:
        # Check for our custom error format (from middleware)
        if "success" in response_json:
            assert response_json["success"] is False, "401 status should have success=False"
            assert "error" in response_json, "401 status should have error object"
        elif "detail" in response_json:
            detail = response_json["detail"]
            if isinstance(detail, dict):
                assert detail.get("success") is False, "401 status should have success=False"
                assert "error" in detail, "401 status should have error object"
    
    # If status is 429, response should indicate rate limit error
    if response.status_code == 429:
        # Check for our custom error format (from middleware)
        if "success" in response_json:
            assert response_json["success"] is False, "429 status should have success=False"
        elif "detail" in response_json:
            detail = response_json["detail"]
            if isinstance(detail, dict):
                assert detail.get("success") is False, "429 status should have success=False"


def test_http_status_code_authentication_error():
    """
    Test that upload without authentication returns an error status.
    
    Validates: Requirements 7.2
    """
    # Create a minimal MP3 file
    fake_mp3 = b"ID3\x04\x00\x00\x00\x00\x00\x00" + b"\x00" * 100
    
    # Prepare form data
    files = {"file": ("test.mp3", BytesIO(fake_mp3), "audio/mpeg")}
    data = {"title": "Test Track"}
    
    # Make request to upload endpoint without storing cookies first
    response = client.post("/api/upload", files=files, data=data)
    
    # Should return an error status (400, 401, or 500 depending on validation order)
    assert response.status_code >= 400, \
        f"Upload without auth should return error status, got {response.status_code}"
    
    # Verify error response structure
    response_json = response.json()
    assert "detail" in response_json or "success" in response_json, \
        "Error response should have detail or success field"


def test_http_status_code_invalid_file_type():
    """
    Test that non-MP3 file returns 400.
    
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
    # Check for our custom error format (from middleware)
    if "success" in response_json:
        assert response_json["success"] is False, "Error should have success=False"
        assert "error" in response_json, "Error should have error object"
    # Or check for detail wrapper
    elif "detail" in response_json:
        detail = response_json["detail"]
        if isinstance(detail, dict):
            assert detail.get("success") is False, "Error should have success=False"
            assert "error" in detail, "Error should have error object"
