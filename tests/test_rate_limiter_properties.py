"""Property-based tests for Rate Limiter

Feature: soundcloud-upload-api, Property 9: Rate Limiting Enforcement
Validates: Requirements 5.1, 5.2
"""

import pytest
from datetime import datetime, timedelta
from hypothesis import given, strategies as st, settings, assume
from unittest.mock import patch

from app.services.rate_limiter import RateLimiter


# Strategy for generating rate limiter configurations
max_uploads_strategy = st.integers(min_value=1, max_value=20)
time_window_strategy = st.integers(min_value=1, max_value=60)  # minutes

# Strategy for generating number of rapid uploads
upload_count_strategy = st.integers(min_value=1, max_value=50)


@settings(max_examples=100)
@given(
    max_uploads=max_uploads_strategy,
    time_window_minutes=time_window_strategy,
    upload_count=upload_count_strategy
)
def test_rate_limiting_enforcement_property(
    max_uploads: int,
    time_window_minutes: int,
    upload_count: int
):
    """
    Property 9: Rate Limiting Enforcement
    
    For any sequence of rapid upload requests exceeding the rate limit threshold,
    subsequent uploads should be delayed or queued rather than immediately processed.
    
    This property verifies that:
    1. Uploads within the limit are allowed
    2. Uploads exceeding the limit are blocked
    3. The rate limiter correctly tracks the sliding time window
    
    Validates: Requirements 5.1, 5.2
    """
    # Create rate limiter with given configuration
    limiter = RateLimiter(max_uploads=max_uploads, time_window_minutes=time_window_minutes)
    
    # Track how many uploads should be allowed
    allowed_count = 0
    blocked_count = 0
    
    # Simulate rapid upload attempts
    for i in range(upload_count):
        can_upload = limiter.can_upload()
        
        if i < max_uploads:
            # First max_uploads should be allowed
            assert can_upload, f"Upload {i+1} should be allowed (within limit of {max_uploads})"
            allowed_count += 1
            limiter.record_upload()
        else:
            # Subsequent uploads should be blocked (rate limit exceeded)
            assert not can_upload, f"Upload {i+1} should be blocked (exceeds limit of {max_uploads})"
            blocked_count += 1
    
    # Verify the counts match expectations
    assert allowed_count == min(upload_count, max_uploads), \
        f"Expected {min(upload_count, max_uploads)} allowed uploads, got {allowed_count}"
    
    if upload_count > max_uploads:
        assert blocked_count == upload_count - max_uploads, \
            f"Expected {upload_count - max_uploads} blocked uploads, got {blocked_count}"
    
    # Verify that can_upload() returns False after hitting the limit
    if upload_count >= max_uploads:
        assert not limiter.can_upload(), "Should not allow uploads after hitting rate limit"
    
    # Verify get_next_available_time() returns a future time when blocked
    if upload_count >= max_uploads:
        next_time = limiter.get_next_available_time()
        current_time = datetime.utcnow()
        assert next_time > current_time, "Next available time should be in the future when rate limited"


@settings(max_examples=100)
@given(
    max_uploads=max_uploads_strategy,
    time_window_minutes=time_window_strategy,
)
def test_rate_limiter_time_window_expiration_property(
    max_uploads: int,
    time_window_minutes: int
):
    """
    Property: Rate limiter should allow uploads again after time window expires.
    
    This verifies the sliding window behavior - old uploads should be removed
    from the tracking window, allowing new uploads.
    
    Validates: Requirements 5.1, 5.2
    """
    limiter = RateLimiter(max_uploads=max_uploads, time_window_minutes=time_window_minutes)
    
    # Fill up the rate limit
    for _ in range(max_uploads):
        assert limiter.can_upload(), "Should be able to upload within limit"
        limiter.record_upload()
    
    # Should be blocked now
    assert not limiter.can_upload(), "Should be blocked after hitting limit"
    
    # Mock time to advance past the time window
    future_time = datetime.utcnow() + timedelta(minutes=time_window_minutes + 1)
    
    with patch('app.services.rate_limiter.datetime') as mock_datetime:
        mock_datetime.utcnow.return_value = future_time
        
        # After time window expires, should be able to upload again
        assert limiter.can_upload(), "Should be able to upload after time window expires"


@settings(max_examples=100)
@given(
    max_uploads=max_uploads_strategy,
    time_window_minutes=time_window_strategy,
)
def test_rate_limiter_next_available_time_property(
    max_uploads: int,
    time_window_minutes: int
):
    """
    Property: get_next_available_time() should return current time when uploads are allowed,
    and a future time when rate limited.
    
    Validates: Requirements 5.1, 5.2
    """
    limiter = RateLimiter(max_uploads=max_uploads, time_window_minutes=time_window_minutes)
    
    # When no uploads have been made, next available time should be now
    next_time = limiter.get_next_available_time()
    current_time = datetime.utcnow()
    time_diff = abs((next_time - current_time).total_seconds())
    assert time_diff < 1, "Next available time should be current time when no uploads made"
    
    # Fill up the rate limit
    for _ in range(max_uploads):
        limiter.record_upload()
    
    # Now next available time should be in the future
    next_time = limiter.get_next_available_time()
    current_time = datetime.utcnow()
    assert next_time > current_time, "Next available time should be in future when rate limited"
    
    # The difference should be approximately the time window
    time_diff_minutes = (next_time - current_time).total_seconds() / 60
    # Allow some tolerance for execution time
    assert 0 < time_diff_minutes <= time_window_minutes + 0.1, \
        f"Next available time should be within time window ({time_window_minutes} minutes), got {time_diff_minutes}"


def test_rate_limiter_basic_example():
    """Basic example test for rate limiting"""
    # Create limiter: max 3 uploads per 5 minutes
    limiter = RateLimiter(max_uploads=3, time_window_minutes=5)
    
    # First 3 uploads should be allowed
    assert limiter.can_upload() is True
    limiter.record_upload()
    
    assert limiter.can_upload() is True
    limiter.record_upload()
    
    assert limiter.can_upload() is True
    limiter.record_upload()
    
    # 4th upload should be blocked
    assert limiter.can_upload() is False


def test_rate_limiter_single_upload_limit():
    """Test rate limiter with limit of 1 upload"""
    limiter = RateLimiter(max_uploads=1, time_window_minutes=10)
    
    # First upload allowed
    assert limiter.can_upload() is True
    limiter.record_upload()
    
    # Second upload blocked
    assert limiter.can_upload() is False


def test_rate_limiter_no_recording():
    """Test that can_upload() doesn't change state"""
    limiter = RateLimiter(max_uploads=2, time_window_minutes=5)
    
    # Checking can_upload() multiple times shouldn't affect the limit
    assert limiter.can_upload() is True
    assert limiter.can_upload() is True
    assert limiter.can_upload() is True
    
    # Should still be able to record uploads
    limiter.record_upload()
    assert limiter.can_upload() is True
    
    limiter.record_upload()
    assert limiter.can_upload() is False


def test_rate_limiter_get_next_available_when_allowed():
    """Test get_next_available_time() when uploads are allowed"""
    limiter = RateLimiter(max_uploads=5, time_window_minutes=10)
    
    # When uploads are allowed, next available time should be now
    next_time = limiter.get_next_available_time()
    current_time = datetime.utcnow()
    
    # Should be within 1 second of current time
    time_diff = abs((next_time - current_time).total_seconds())
    assert time_diff < 1


def test_rate_limiter_get_next_available_when_blocked():
    """Test get_next_available_time() when rate limited"""
    limiter = RateLimiter(max_uploads=2, time_window_minutes=10)
    
    # Fill the limit
    limiter.record_upload()
    limiter.record_upload()
    
    # Get next available time
    next_time = limiter.get_next_available_time()
    current_time = datetime.utcnow()
    
    # Should be in the future
    assert next_time > current_time
    
    # Should be approximately 10 minutes in the future
    time_diff_minutes = (next_time - current_time).total_seconds() / 60
    assert 9.9 < time_diff_minutes <= 10.1  # Allow small tolerance
