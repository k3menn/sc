"""Property-based tests for UploadService

Feature: soundcloud-upload-api, Property 8: Title Default Behavior
Validates: Requirements 3.3
"""

import pytest
from hypothesis import given, strategies as st, assume
from unittest.mock import Mock, MagicMock
from io import BytesIO

from app.services.upload_service import UploadService
from app.services.cookie_manager import CookieManager
from app.services.file_validator import FileValidator, ValidationResult
from app.services.rate_limiter import RateLimiter
from app.services.soundcloud_client import SoundCloudClient, SoundCloudUploadResponse
from app.models.schemas import TrackMetadata, Privacy, CookieData


# Strategy for generating filenames (with and without .mp3 extension)
filename_strategy = st.one_of(
    # Filenames without extension
    st.text(min_size=1, max_size=100, alphabet=st.characters(
        blacklist_categories=('Cs', 'Cc'),
        blacklist_characters='/\\:*?"<>|\x00'
    )),
    # Filenames with .mp3 extension
    st.text(min_size=1, max_size=100, alphabet=st.characters(
        blacklist_categories=('Cs', 'Cc'),
        blacklist_characters='/\\:*?"<>|\x00'
    )).map(lambda s: f"{s}.mp3"),
    # Filenames with .MP3 extension (uppercase)
    st.text(min_size=1, max_size=100, alphabet=st.characters(
        blacklist_categories=('Cs', 'Cc'),
        blacklist_characters='/\\:*?"<>|\x00'
    )).map(lambda s: f"{s}.MP3")
)


@given(filename=filename_strategy)
def test_title_default_behavior_property(filename: str):
    """
    Property 8: Title Default Behavior
    
    For any upload request without a title field, the system should use the
    filename as the track title (with .mp3 extension removed if present).
    
    Validates: Requirements 3.3
    """
    # Filter out empty or whitespace-only filenames
    assume(filename and filename.strip())
    
    # Create mock dependencies
    mock_cookie_manager = Mock(spec=CookieManager)
    mock_file_validator = Mock(spec=FileValidator)
    mock_rate_limiter = Mock(spec=RateLimiter)
    mock_soundcloud_client = Mock(spec=SoundCloudClient)
    
    # Configure mocks for successful upload
    mock_cookie_manager.get_cookies.return_value = CookieData(
        oauth_token="test_token",
        sc_anonymous_id="test_id"
    )
    mock_cookie_manager.validate_cookies.return_value = True
    
    mock_file_validator.validate_file.return_value = ValidationResult(valid=True)
    mock_rate_limiter.can_upload.return_value = True
    
    mock_soundcloud_client.upload_track.return_value = SoundCloudUploadResponse(
        track_url="https://soundcloud.com/user/track",
        track_id="12345",
        permalink="track"
    )
    
    # Create UploadService with mocked dependencies
    upload_service = UploadService(
        cookie_manager=mock_cookie_manager,
        file_validator=mock_file_validator,
        rate_limiter=mock_rate_limiter,
        soundcloud_client=mock_soundcloud_client
    )
    
    # Create metadata WITHOUT a title (or with empty/whitespace title)
    metadata = TrackMetadata(
        title=None,  # No title provided
        filename=filename
    )
    
    # Create minimal valid MP3 file data
    file_data = b"fake_mp3_data"
    
    # Upload the track
    result = upload_service.upload_track(file_data, metadata)
    
    # Verify upload was successful
    assert result.success is True
    
    # Verify that upload_track was called on the SoundCloud client
    assert mock_soundcloud_client.upload_track.called
    
    # Get the metadata that was passed to the SoundCloud client
    call_args = mock_soundcloud_client.upload_track.call_args
    uploaded_metadata = call_args.kwargs['metadata']
    
    # Verify the title was set from the filename
    assert uploaded_metadata.title is not None
    assert uploaded_metadata.title != ""
    
    # Calculate expected title (filename with .mp3 extension removed)
    expected_title = filename
    if filename.lower().endswith('.mp3'):
        expected_title = filename[:-4]
    
    # Verify the title matches the expected value
    assert uploaded_metadata.title == expected_title


@given(
    filename=filename_strategy,
    empty_title=st.sampled_from([None, "", "   ", "\t", "\n"])
)
def test_title_default_with_empty_titles(filename: str, empty_title: str | None):
    """
    Property 8: Title Default Behavior (with various empty title values)
    
    For any upload request with an empty, whitespace, or None title,
    the system should use the filename as the track title.
    
    Validates: Requirements 3.3
    """
    # Filter out empty or whitespace-only filenames
    assume(filename and filename.strip())
    
    # Create mock dependencies
    mock_cookie_manager = Mock(spec=CookieManager)
    mock_file_validator = Mock(spec=FileValidator)
    mock_rate_limiter = Mock(spec=RateLimiter)
    mock_soundcloud_client = Mock(spec=SoundCloudClient)
    
    # Configure mocks for successful upload
    mock_cookie_manager.get_cookies.return_value = CookieData(
        oauth_token="test_token",
        sc_anonymous_id="test_id"
    )
    mock_cookie_manager.validate_cookies.return_value = True
    
    mock_file_validator.validate_file.return_value = ValidationResult(valid=True)
    mock_rate_limiter.can_upload.return_value = True
    
    mock_soundcloud_client.upload_track.return_value = SoundCloudUploadResponse(
        track_url="https://soundcloud.com/user/track",
        track_id="12345",
        permalink="track"
    )
    
    # Create UploadService with mocked dependencies
    upload_service = UploadService(
        cookie_manager=mock_cookie_manager,
        file_validator=mock_file_validator,
        rate_limiter=mock_rate_limiter,
        soundcloud_client=mock_soundcloud_client
    )
    
    # Create metadata with empty/whitespace title
    metadata = TrackMetadata(
        title=empty_title,
        filename=filename
    )
    
    # Create minimal valid MP3 file data
    file_data = b"fake_mp3_data"
    
    # Upload the track
    result = upload_service.upload_track(file_data, metadata)
    
    # Verify upload was successful
    assert result.success is True
    
    # Get the metadata that was passed to the SoundCloud client
    call_args = mock_soundcloud_client.upload_track.call_args
    uploaded_metadata = call_args.kwargs['metadata']
    
    # Verify the title was set from the filename (not the empty title)
    assert uploaded_metadata.title is not None
    assert uploaded_metadata.title.strip() != ""
    
    # Calculate expected title
    expected_title = filename
    if filename.lower().endswith('.mp3'):
        expected_title = filename[:-4]
    
    # Verify the title matches the expected value
    assert uploaded_metadata.title == expected_title


def test_title_default_with_no_filename():
    """Test that when both title and filename are missing, a default is used"""
    # Create mock dependencies
    mock_cookie_manager = Mock(spec=CookieManager)
    mock_file_validator = Mock(spec=FileValidator)
    mock_rate_limiter = Mock(spec=RateLimiter)
    mock_soundcloud_client = Mock(spec=SoundCloudClient)
    
    # Configure mocks for successful upload
    mock_cookie_manager.get_cookies.return_value = CookieData(
        oauth_token="test_token",
        sc_anonymous_id="test_id"
    )
    mock_cookie_manager.validate_cookies.return_value = True
    
    mock_file_validator.validate_file.return_value = ValidationResult(valid=True)
    mock_rate_limiter.can_upload.return_value = True
    
    mock_soundcloud_client.upload_track.return_value = SoundCloudUploadResponse(
        track_url="https://soundcloud.com/user/track",
        track_id="12345",
        permalink="track"
    )
    
    # Create UploadService with mocked dependencies
    upload_service = UploadService(
        cookie_manager=mock_cookie_manager,
        file_validator=mock_file_validator,
        rate_limiter=mock_rate_limiter,
        soundcloud_client=mock_soundcloud_client
    )
    
    # Create metadata with no title and no filename
    metadata = TrackMetadata(
        title=None,
        filename=""
    )
    
    # Create minimal valid MP3 file data
    file_data = b"fake_mp3_data"
    
    # Upload the track
    result = upload_service.upload_track(file_data, metadata)
    
    # Verify upload was successful
    assert result.success is True
    
    # Get the metadata that was passed to the SoundCloud client
    call_args = mock_soundcloud_client.upload_track.call_args
    uploaded_metadata = call_args.kwargs['metadata']
    
    # Verify a default title was set
    assert uploaded_metadata.title is not None
    assert uploaded_metadata.title == "Untitled"


def test_title_provided_is_preserved():
    """Test that when a title is provided, it is preserved and not replaced"""
    # Create mock dependencies
    mock_cookie_manager = Mock(spec=CookieManager)
    mock_file_validator = Mock(spec=FileValidator)
    mock_rate_limiter = Mock(spec=RateLimiter)
    mock_soundcloud_client = Mock(spec=SoundCloudClient)
    
    # Configure mocks for successful upload
    mock_cookie_manager.get_cookies.return_value = CookieData(
        oauth_token="test_token",
        sc_anonymous_id="test_id"
    )
    mock_cookie_manager.validate_cookies.return_value = True
    
    mock_file_validator.validate_file.return_value = ValidationResult(valid=True)
    mock_rate_limiter.can_upload.return_value = True
    
    mock_soundcloud_client.upload_track.return_value = SoundCloudUploadResponse(
        track_url="https://soundcloud.com/user/track",
        track_id="12345",
        permalink="track"
    )
    
    # Create UploadService with mocked dependencies
    upload_service = UploadService(
        cookie_manager=mock_cookie_manager,
        file_validator=mock_file_validator,
        rate_limiter=mock_rate_limiter,
        soundcloud_client=mock_soundcloud_client
    )
    
    # Create metadata with a specific title
    provided_title = "My Custom Track Title"
    metadata = TrackMetadata(
        title=provided_title,
        filename="different_filename.mp3"
    )
    
    # Create minimal valid MP3 file data
    file_data = b"fake_mp3_data"
    
    # Upload the track
    result = upload_service.upload_track(file_data, metadata)
    
    # Verify upload was successful
    assert result.success is True
    
    # Get the metadata that was passed to the SoundCloud client
    call_args = mock_soundcloud_client.upload_track.call_args
    uploaded_metadata = call_args.kwargs['metadata']
    
    # Verify the provided title was preserved (not replaced with filename)
    assert uploaded_metadata.title == provided_title
