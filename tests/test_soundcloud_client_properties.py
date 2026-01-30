"""
Property-based tests for SoundCloud HTTP Client

These tests verify universal properties of the SoundCloud client's behavior
across many randomized inputs.

Feature: soundcloud-upload-api
"""

import pytest
from hypothesis import given, strategies as st, settings
from unittest.mock import Mock, patch, MagicMock
from app.services.soundcloud_client import SoundCloudClient, SoundCloudUploadResponse
from app.models.schemas import CookieData, TrackMetadata, Privacy


# Strategies for generating test data
@st.composite
def cookie_data_strategy(draw):
    """Generate random valid CookieData"""
    return CookieData(
        oauth_token=draw(st.text(min_size=10, max_size=100, alphabet=st.characters(blacklist_categories=('Cs',)))),
        sc_anonymous_id=draw(st.text(min_size=10, max_size=100, alphabet=st.characters(blacklist_categories=('Cs',)))),
        datadome=draw(st.text(min_size=10, max_size=200, alphabet=st.characters(blacklist_categories=('Cs',)))),
        other_cookies=draw(st.dictionaries(
            st.text(min_size=1, max_size=20, alphabet=st.characters(blacklist_categories=('Cs',))),
            st.text(min_size=1, max_size=50, alphabet=st.characters(blacklist_categories=('Cs',))),
            max_size=5
        ))
    )


@st.composite
def track_metadata_strategy(draw):
    """Generate random TrackMetadata"""
    privacy_choice = draw(st.sampled_from([Privacy.PUBLIC, Privacy.PRIVATE, Privacy.UNLISTED]))
    return TrackMetadata(
        title=draw(st.one_of(st.none(), st.text(min_size=1, max_size=200))),
        description=draw(st.one_of(st.none(), st.text(min_size=0, max_size=500))),
        tags=draw(st.one_of(st.none(), st.lists(st.text(min_size=1, max_size=30), max_size=10))),
        privacy=privacy_choice,
        filename=draw(st.text(min_size=1, max_size=100, alphabet=st.characters(blacklist_categories=('Cs',))))
    )


@st.composite
def upload_response_data_strategy(draw):
    """Generate random successful upload response data"""
    track_id = draw(st.integers(min_value=1, max_value=999999999))
    username = draw(st.text(min_size=3, max_size=50, alphabet=st.characters(whitelist_categories=('L', 'N'), whitelist_characters='-_')))
    permalink = draw(st.text(min_size=3, max_size=100, alphabet=st.characters(whitelist_categories=('L', 'N'), whitelist_characters='-_')))
    
    return {
        "id": track_id,
        "permalink": permalink,
        "user": {
            "permalink": username
        },
        "title": draw(st.text(min_size=1, max_size=200)),
        "description": draw(st.text(min_size=0, max_size=500))
    }


# Feature: soundcloud-upload-api, Property 5: Successful Upload Response Structure
# Validates: Requirements 2.4, 4.2
@settings(max_examples=100, deadline=None)
@given(
    cookies=cookie_data_strategy(),
    metadata=track_metadata_strategy(),
    file_data=st.binary(min_size=100, max_size=1000),
    response_data=upload_response_data_strategy()
)
def test_property_successful_upload_response_structure(cookies, metadata, file_data, response_data):
    """
    Property 5: Successful Upload Response Structure
    
    For any successful upload, the response should contain a valid SoundCloud 
    track URL, track ID, success status, and all fields should be non-empty strings.
    
    Validates: Requirements 2.4, 4.2
    """
    client = SoundCloudClient()
    
    # Mock the HTTP client and responses
    with patch.object(client, '_get_client') as mock_get_client:
        mock_http_client = MagicMock()
        mock_get_client.return_value = mock_http_client
        
        # Mock the three-step upload process
        # Step 1: Upload credentials
        mock_http_client.post.side_effect = [
            # Response for upload credentials request
            Mock(
                status_code=201,
                json=lambda: {
                    "upload_url": "https://storage.example.com/upload",
                    "upload_token": "test_token_123",
                    "upload_fields": {}
                }
            ),
            # Response for file upload to storage
            Mock(status_code=200),
            # Response for track finalization
            Mock(
                status_code=201,
                json=lambda: response_data
            )
        ]
        
        # Perform upload
        result = client.upload_track(file_data, metadata, cookies)
        
        # Property: Response must be a SoundCloudUploadResponse
        assert isinstance(result, SoundCloudUploadResponse)
        
        # Property: All required fields must be present and non-empty strings
        assert isinstance(result.track_url, str)
        assert len(result.track_url) > 0
        assert result.track_url.startswith("https://soundcloud.com/")
        
        assert isinstance(result.track_id, str)
        assert len(result.track_id) > 0
        
        assert isinstance(result.permalink, str)
        assert len(result.permalink) > 0
        
        # Property: track_url should contain the permalink
        assert result.permalink in result.track_url
        
        # Property: track_id should match the response data
        assert result.track_id == str(response_data["id"])


# Feature: soundcloud-upload-api, Property 5: Successful Upload Response Structure (Edge Case)
# Validates: Requirements 2.4, 4.2
def test_property_upload_response_structure_with_minimal_data():
    """
    Property 5: Successful Upload Response Structure (Edge Case)
    
    Test that even with minimal response data, the structure is maintained.
    
    Validates: Requirements 2.4, 4.2
    """
    client = SoundCloudClient()
    
    cookies = CookieData(
        oauth_token="test_token",
        sc_anonymous_id="test_anon_id",
        datadome="test_datadome_token"
    )
    
    metadata = TrackMetadata(
        title="Test Track",
        filename="test.mp3"
    )
    
    file_data = b"fake mp3 data"
    
    # Mock with minimal valid response
    with patch.object(client, '_get_client') as mock_get_client:
        mock_http_client = MagicMock()
        mock_get_client.return_value = mock_http_client
        
        mock_http_client.post.side_effect = [
            Mock(
                status_code=201,
                json=lambda: {
                    "upload_url": "https://storage.example.com/upload",
                    "upload_token": "token",
                    "upload_fields": {}
                }
            ),
            Mock(status_code=200),
            Mock(
                status_code=201,
                json=lambda: {
                    "id": 12345,
                    "permalink": "test-track",
                    "user": {"permalink": "testuser"}
                }
            )
        ]
        
        result = client.upload_track(file_data, metadata, cookies)
        
        # All fields must still be present and valid
        assert isinstance(result.track_url, str)
        assert len(result.track_url) > 0
        assert isinstance(result.track_id, str)
        assert len(result.track_id) > 0
        assert isinstance(result.permalink, str)
        assert len(result.permalink) > 0



# Feature: soundcloud-upload-api, Property 6: Upload Failure Error Messages
# Validates: Requirements 2.5
@settings(max_examples=100, deadline=None)
@given(
    cookies=cookie_data_strategy(),
    metadata=track_metadata_strategy(),
    file_data=st.binary(min_size=100, max_size=1000),
    error_status=st.sampled_from([400, 401, 403, 404, 500, 502, 503]),
    error_message=st.text(min_size=5, max_size=200)
)
def test_property_upload_failure_error_messages(cookies, metadata, file_data, error_status, error_message):
    """
    Property 6: Upload Failure Error Messages
    
    For any failed upload attempt, the service should return a descriptive 
    error message with error code and details.
    
    Validates: Requirements 2.5
    """
    client = SoundCloudClient()
    
    # Mock the HTTP client to simulate various failure scenarios
    with patch.object(client, '_get_client') as mock_get_client:
        mock_http_client = MagicMock()
        mock_get_client.return_value = mock_http_client
        
        # Simulate failure at upload credentials step
        mock_http_client.post.return_value = Mock(
            status_code=error_status,
            text=error_message
        )
        
        # Property: Upload should raise an exception with descriptive message
        with pytest.raises(Exception) as exc_info:
            client.upload_track(file_data, metadata, cookies)
        
        # Property: Exception message should be non-empty and descriptive
        error_str = str(exc_info.value)
        assert len(error_str) > 0
        assert "Upload failed" in error_str or "Failed" in error_str
        
        # Property: Error message should contain context about what failed
        # (either status code or original error message)
        assert str(error_status) in error_str or error_message in error_str or "upload" in error_str.lower()


# Feature: soundcloud-upload-api, Property 6: Upload Failure Error Messages (File Upload Failure)
# Validates: Requirements 2.5
@settings(max_examples=100, deadline=None)
@given(
    cookies=cookie_data_strategy(),
    metadata=track_metadata_strategy(),
    file_data=st.binary(min_size=100, max_size=1000),
    error_status=st.sampled_from([400, 403, 500, 503])
)
def test_property_upload_failure_at_file_upload_step(cookies, metadata, file_data, error_status):
    """
    Property 6: Upload Failure Error Messages (File Upload Step)
    
    For any failed upload at the file upload step, the service should return 
    a descriptive error message.
    
    Validates: Requirements 2.5
    """
    client = SoundCloudClient()
    
    with patch.object(client, '_get_client') as mock_get_client:
        mock_http_client = MagicMock()
        mock_get_client.return_value = mock_http_client
        
        # Mock successful credentials request, but failed file upload
        mock_http_client.post.side_effect = [
            # Successful credentials request
            Mock(
                status_code=201,
                json=lambda: {
                    "upload_url": "https://storage.example.com/upload",
                    "upload_token": "test_token",
                    "upload_fields": {}
                }
            ),
            # Failed file upload
            Mock(
                status_code=error_status,
                text=f"Storage error: {error_status}"
            )
        ]
        
        # Property: Should raise exception with descriptive message
        with pytest.raises(Exception) as exc_info:
            client.upload_track(file_data, metadata, cookies)
        
        error_str = str(exc_info.value)
        assert len(error_str) > 0
        assert "Failed to upload file to storage" in error_str or "Upload failed" in error_str


# Feature: soundcloud-upload-api, Property 6: Upload Failure Error Messages (Finalization Failure)
# Validates: Requirements 2.5
@settings(max_examples=100, deadline=None)
@given(
    cookies=cookie_data_strategy(),
    metadata=track_metadata_strategy(),
    file_data=st.binary(min_size=100, max_size=1000),
    error_status=st.sampled_from([400, 401, 422, 500])
)
def test_property_upload_failure_at_finalization_step(cookies, metadata, file_data, error_status):
    """
    Property 6: Upload Failure Error Messages (Finalization Step)
    
    For any failed upload at the finalization step, the service should return 
    a descriptive error message.
    
    Validates: Requirements 2.5
    """
    client = SoundCloudClient()
    
    with patch.object(client, '_get_client') as mock_get_client:
        mock_http_client = MagicMock()
        mock_get_client.return_value = mock_http_client
        
        # Mock successful credentials and file upload, but failed finalization
        mock_http_client.post.side_effect = [
            # Successful credentials request
            Mock(
                status_code=201,
                json=lambda: {
                    "upload_url": "https://storage.example.com/upload",
                    "upload_token": "test_token",
                    "upload_fields": {}
                }
            ),
            # Successful file upload
            Mock(status_code=200),
            # Failed finalization
            Mock(
                status_code=error_status,
                text=f"Finalization error: {error_status}"
            )
        ]
        
        # Property: Should raise exception with descriptive message
        with pytest.raises(Exception) as exc_info:
            client.upload_track(file_data, metadata, cookies)
        
        error_str = str(exc_info.value)
        assert len(error_str) > 0
        assert "Failed to finalize track" in error_str or "Upload failed" in error_str


# Feature: soundcloud-upload-api, Property 6: Upload Failure Error Messages (Edge Case)
# Validates: Requirements 2.5
def test_property_upload_failure_with_empty_error_message():
    """
    Property 6: Upload Failure Error Messages (Edge Case)
    
    Even when the server returns an empty error message, our client should 
    still provide a descriptive error.
    
    Validates: Requirements 2.5
    """
    client = SoundCloudClient()
    
    cookies = CookieData(
        oauth_token="test_token",
        sc_anonymous_id="test_anon_id",
        datadome="test_datadome_token"
    )
    
    metadata = TrackMetadata(
        title="Test Track",
        filename="test.mp3"
    )
    
    file_data = b"fake mp3 data"
    
    with patch.object(client, '_get_client') as mock_get_client:
        mock_http_client = MagicMock()
        mock_get_client.return_value = mock_http_client
        
        # Mock failure with empty error message
        mock_http_client.post.return_value = Mock(
            status_code=500,
            text=""
        )
        
        # Should still raise exception with descriptive message
        with pytest.raises(Exception) as exc_info:
            client.upload_track(file_data, metadata, cookies)
        
        error_str = str(exc_info.value)
        assert len(error_str) > 0
        # Should contain status code at minimum
        assert "500" in error_str or "failed" in error_str.lower()
