"""Property-based tests for metadata acceptance

Feature: soundcloud-upload-api, Property 7: Metadata Acceptance
Validates: Requirements 3.1, 3.4
"""

import pytest
from hypothesis import given, strategies as st
from pydantic import ValidationError

from app.models import TrackMetadata, Privacy


# Strategy for generating valid privacy values
privacy_strategy = st.sampled_from([Privacy.PUBLIC, Privacy.PRIVATE, Privacy.UNLISTED])

# Strategy for generating optional strings (including None)
optional_string_strategy = st.one_of(
    st.none(),
    st.text(min_size=0, max_size=1000)
)

# Strategy for generating optional tag lists
optional_tags_strategy = st.one_of(
    st.none(),
    st.lists(st.text(min_size=1, max_size=50), min_size=0, max_size=20)
)

# Strategy for generating filenames
filename_strategy = st.text(min_size=1, max_size=255, alphabet=st.characters(
    blacklist_categories=('Cs', 'Cc'),  # Exclude surrogates and control characters
    blacklist_characters='\x00'
))


@given(
    title=optional_string_strategy,
    description=optional_string_strategy,
    tags=optional_tags_strategy,
    privacy=privacy_strategy,
    filename=filename_strategy
)
def test_metadata_acceptance_property(
    title: str | None,
    description: str | None,
    tags: list[str] | None,
    privacy: Privacy,
    filename: str
):
    """
    Property 7: Metadata Acceptance
    
    For any combination of optional metadata fields (title, description, tags, privacy),
    the upload service should accept and process the request without errors.
    
    Validates: Requirements 3.1, 3.4
    """
    # Create TrackMetadata with various combinations of optional fields
    try:
        metadata = TrackMetadata(
            title=title,
            description=description,
            tags=tags,
            privacy=privacy,
            filename=filename
        )
        
        # Verify the metadata object was created successfully
        assert metadata is not None
        
        # Verify privacy is set correctly
        assert metadata.privacy in [Privacy.PUBLIC, Privacy.PRIVATE, Privacy.UNLISTED]
        
        # Verify filename is preserved
        assert metadata.filename == filename
        
        # Verify optional fields are handled correctly
        assert metadata.title == title
        assert metadata.description == description
        assert metadata.tags == tags
        
    except ValidationError as e:
        # If validation fails, it should only be for legitimate reasons
        # (e.g., strings too long, too many tags)
        error_messages = str(e)
        
        # Check if the error is due to exceeding limits
        valid_error_reasons = [
            "exceeds maximum length",
            "Maximum 50 tags allowed",
            "Tag exceeds maximum length"
        ]
        
        # Ensure the validation error is for a valid reason
        assert any(reason in error_messages for reason in valid_error_reasons), \
            f"Unexpected validation error: {error_messages}"


@given(
    title=st.one_of(st.none(), st.text(max_size=100)),
    description=st.one_of(st.none(), st.text(max_size=500)),
    tags=st.one_of(st.none(), st.lists(st.text(min_size=1, max_size=30), max_size=10)),
    privacy=privacy_strategy
)
def test_metadata_acceptance_with_reasonable_limits(
    title: str | None,
    description: str | None,
    tags: list[str] | None,
    privacy: Privacy
):
    """
    Property 7: Metadata Acceptance (with reasonable limits)
    
    For any combination of optional metadata fields within reasonable limits,
    the system should always accept them without errors.
    
    Validates: Requirements 3.1, 3.4
    """
    # With reasonable limits, metadata should always be accepted
    metadata = TrackMetadata(
        title=title,
        description=description,
        tags=tags,
        privacy=privacy,
        filename="test.mp3"
    )
    
    # Verify the metadata object was created successfully
    assert metadata is not None
    assert metadata.privacy == privacy
    assert metadata.title == title
    assert metadata.description == description
    assert metadata.tags == tags


def test_metadata_all_none():
    """Test that metadata can be created with all optional fields as None"""
    metadata = TrackMetadata(filename="test.mp3")
    
    assert metadata.title is None
    assert metadata.description is None
    assert metadata.tags is None
    assert metadata.privacy == Privacy.PUBLIC  # Default value
    assert metadata.filename == "test.mp3"


def test_metadata_all_provided():
    """Test that metadata can be created with all fields provided"""
    metadata = TrackMetadata(
        title="Test Track",
        description="Test Description",
        tags=["tag1", "tag2", "tag3"],
        privacy=Privacy.PRIVATE,
        filename="test.mp3"
    )
    
    assert metadata.title == "Test Track"
    assert metadata.description == "Test Description"
    assert metadata.tags == ["tag1", "tag2", "tag3"]
    assert metadata.privacy == Privacy.PRIVATE
    assert metadata.filename == "test.mp3"
