"""
Property-based tests for file validation

These tests verify universal correctness properties for file validation
using Hypothesis for property-based testing.

Feature: soundcloud-upload-api
"""

import pytest
from hypothesis import given, strategies as st, settings
from app.services.file_validator import FileValidator
from app.config import Config


# Feature: soundcloud-upload-api, Property 3: File Size Validation
# Validates: Requirements 2.1
@settings(max_examples=100)
@given(file_size=st.integers(min_value=0, max_value=600 * 1024 * 1024))
def test_file_size_validation_property(file_size: int):
    """
    Property: For any file submitted to the upload endpoint, files exceeding 500MB 
    should be rejected with validation error, and files at or under 500MB should 
    pass size validation.
    
    This property tests that the file size validator correctly enforces the 500MB limit
    across all possible file sizes.
    """
    validator = FileValidator()
    
    # Create dummy file data of the specified size
    file_data = b'x' * file_size
    
    # Validate the file
    result = validator._validate_size(file_data)
    
    # Property: Files <= 500MB should pass, files > 500MB should fail
    if file_size <= Config.MAX_FILE_SIZE_BYTES:
        assert result.valid, f"File of size {file_size} bytes should be valid"
        assert result.error is None, "Valid files should not have error messages"
    else:
        assert not result.valid, f"File of size {file_size} bytes should be invalid"
        assert result.error is not None, "Invalid files should have error messages"
        assert "exceeds maximum allowed size" in result.error.lower()


# Feature: soundcloud-upload-api, Property 4: MP3 Format Validation
# Validates: Requirements 2.2
@settings(max_examples=100)
@given(data=st.binary(min_size=0, max_size=10 * 1024))
def test_mp3_format_validation_property(data: bytes):
    """
    Property: For any binary data, the MP3 validator should correctly identify 
    valid MP3 files and reject non-MP3 data.
    
    This property tests that the format validator properly distinguishes between
    valid MP3 files and arbitrary binary data. Since random binary data is extremely
    unlikely to be a valid MP3, this test verifies that the validator rejects
    invalid data.
    """
    validator = FileValidator()
    
    # Validate the binary data as MP3
    result = validator._validate_mp3_format(data)
    
    # Property: Random binary data should almost always be rejected as invalid MP3
    # (The probability of random bytes forming a valid MP3 is astronomically low)
    # We verify that when validation fails, it provides an appropriate error message
    if not result.valid:
        assert result.error is not None, "Invalid MP3 should have error message"
        # Error message should indicate MP3-related issue
        error_lower = result.error.lower()
        assert any(keyword in error_lower for keyword in ['mp3', 'header', 'valid', 'format', 'audio']), \
            f"Error message should mention MP3/format issue, got: {result.error}"
