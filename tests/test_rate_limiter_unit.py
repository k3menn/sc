"""Unit tests for Rate Limiter edge cases

Tests boundary conditions and time window expiration behavior.
Validates: Requirements 5.1, 5.2
"""

import pytest
from datetime import datetime, timedelta
from unittest.mock import patch

from app.services.rate_limiter import RateLimiter


def test_exactly_at_limit():
    """Test boundary condition: exactly at the rate limit"""
    limiter = RateLimiter(max_uploads=5, time_window_minutes=10)
    
    # Record exactly max_uploads uploads
    for i in range(5):
        assert limiter.can_upload() is True, f"Upload {i+1} should be allowed"
        limiter.record_upload()
    
    # The 6th upload should be blocked (exactly at limit)
    assert limiter.can_upload() is False, "Upload should be blocked when exactly at limit"
    
    # Verify next available time is in the future
    next_time = limiter.get_next_available_time()
    current_time = datetime.utcnow()
    assert next_time > current_time, "Next available time should be in future at limit"


def test_one_over_limit():
    """Test boundary condition: one upload over the limit"""
    limiter = RateLimiter(max_uploads=3, time_window_minutes=5)
    
    # Fill the limit
    for _ in range(3):
        limiter.record_upload()
    
    # Try one more
    assert limiter.can_upload() is False
    
    # Verify we can't upload even after checking multiple times
    assert limiter.can_upload() is False
    assert limiter.can_upload() is False


def test_time_window_expiration_exact():
    """Test that uploads are allowed exactly when time window expires"""
    limiter = RateLimiter(max_uploads=2, time_window_minutes=10)
    
    # Record uploads at a specific time
    base_time = datetime(2024, 1, 1, 12, 0, 0)
    
    with patch('app.services.rate_limiter.datetime') as mock_datetime:
        mock_datetime.utcnow.return_value = base_time
        
        # Record 2 uploads
        limiter.record_upload()
        limiter.record_upload()
        
        # Should be blocked
        assert limiter.can_upload() is False
    
    # Advance time to just before expiration (9 minutes 59 seconds)
    almost_expired_time = base_time + timedelta(minutes=9, seconds=59)
    
    with patch('app.services.rate_limiter.datetime') as mock_datetime:
        mock_datetime.utcnow.return_value = almost_expired_time
        
        # Should still be blocked
        assert limiter.can_upload() is False
    
    # Advance time to exactly at expiration (10 minutes)
    # Note: An upload at T=0 is still within the window at T=10 (not expired yet)
    expired_time = base_time + timedelta(minutes=10)
    
    with patch('app.services.rate_limiter.datetime') as mock_datetime:
        mock_datetime.utcnow.return_value = expired_time
        
        # Should still be blocked (uploads at T=0 are still in the 10-minute window)
        assert limiter.can_upload() is False
    
    # Advance time to just past expiration (10 minutes 1 second)
    past_expired_time = base_time + timedelta(minutes=10, seconds=1)
    
    with patch('app.services.rate_limiter.datetime') as mock_datetime:
        mock_datetime.utcnow.return_value = past_expired_time
        
        # Should now be allowed (oldest upload has expired)
        assert limiter.can_upload() is True


def test_time_window_expiration_partial():
    """Test that only expired uploads are removed from the window"""
    limiter = RateLimiter(max_uploads=3, time_window_minutes=10)
    
    base_time = datetime(2024, 1, 1, 12, 0, 0)
    
    # Record first upload at T=0
    with patch('app.services.rate_limiter.datetime') as mock_datetime:
        mock_datetime.utcnow.return_value = base_time
        limiter.record_upload()
    
    # Record second upload at T=5 minutes
    with patch('app.services.rate_limiter.datetime') as mock_datetime:
        mock_datetime.utcnow.return_value = base_time + timedelta(minutes=5)
        limiter.record_upload()
    
    # Record third upload at T=8 minutes
    with patch('app.services.rate_limiter.datetime') as mock_datetime:
        mock_datetime.utcnow.return_value = base_time + timedelta(minutes=8)
        limiter.record_upload()
    
    # At T=8, should be at limit
    with patch('app.services.rate_limiter.datetime') as mock_datetime:
        mock_datetime.utcnow.return_value = base_time + timedelta(minutes=8)
        assert limiter.can_upload() is False
    
    # At T=11 minutes, first upload (T=0) should have expired
    # But second (T=5) and third (T=8) are still in window
    with patch('app.services.rate_limiter.datetime') as mock_datetime:
        mock_datetime.utcnow.return_value = base_time + timedelta(minutes=11)
        # Should be able to upload (only 2 in window now)
        assert limiter.can_upload() is True
        limiter.record_upload()
        
        # Now should be at limit again (3 uploads in window)
        assert limiter.can_upload() is False


def test_time_window_expiration_all():
    """Test that all uploads expire after time window"""
    limiter = RateLimiter(max_uploads=5, time_window_minutes=10)
    
    base_time = datetime(2024, 1, 1, 12, 0, 0)
    
    # Fill the limit at T=0
    with patch('app.services.rate_limiter.datetime') as mock_datetime:
        mock_datetime.utcnow.return_value = base_time
        for _ in range(5):
            limiter.record_upload()
        
        # Should be blocked
        assert limiter.can_upload() is False
    
    # At T=11 minutes, all uploads should have expired
    with patch('app.services.rate_limiter.datetime') as mock_datetime:
        mock_datetime.utcnow.return_value = base_time + timedelta(minutes=11)
        
        # Should be able to upload again
        assert limiter.can_upload() is True
        
        # Should be able to fill the limit again
        for _ in range(5):
            assert limiter.can_upload() is True
            limiter.record_upload()
        
        # Should be blocked again
        assert limiter.can_upload() is False


def test_zero_uploads_in_window():
    """Test behavior when no uploads have been made"""
    limiter = RateLimiter(max_uploads=5, time_window_minutes=10)
    
    # Should be able to upload
    assert limiter.can_upload() is True
    
    # Next available time should be now
    next_time = limiter.get_next_available_time()
    current_time = datetime.utcnow()
    time_diff = abs((next_time - current_time).total_seconds())
    assert time_diff < 1, "Next available time should be current time"


def test_one_upload_below_limit():
    """Test behavior with one upload below the limit"""
    limiter = RateLimiter(max_uploads=5, time_window_minutes=10)
    
    # Record one upload
    limiter.record_upload()
    
    # Should still be able to upload (4 more allowed)
    assert limiter.can_upload() is True


def test_rapid_can_upload_checks():
    """Test that multiple can_upload() calls don't affect state"""
    limiter = RateLimiter(max_uploads=3, time_window_minutes=10)
    
    # Check can_upload many times without recording
    for _ in range(100):
        assert limiter.can_upload() is True
    
    # Should still be able to record all uploads
    for i in range(3):
        assert limiter.can_upload() is True
        limiter.record_upload()
    
    # Now should be blocked
    assert limiter.can_upload() is False


def test_get_next_available_time_precision():
    """Test that get_next_available_time() returns precise time"""
    limiter = RateLimiter(max_uploads=1, time_window_minutes=5)
    
    base_time = datetime(2024, 1, 1, 12, 0, 0)
    
    with patch('app.services.rate_limiter.datetime') as mock_datetime:
        mock_datetime.utcnow.return_value = base_time
        limiter.record_upload()
        
        # Get next available time
        next_time = limiter.get_next_available_time()
        
        # Should be exactly 5 minutes in the future
        expected_time = base_time + timedelta(minutes=5)
        assert next_time == expected_time


def test_multiple_time_windows():
    """Test behavior across multiple time windows"""
    limiter = RateLimiter(max_uploads=2, time_window_minutes=5)
    
    base_time = datetime(2024, 1, 1, 12, 0, 0)
    
    # First window: T=0 to T=5
    with patch('app.services.rate_limiter.datetime') as mock_datetime:
        mock_datetime.utcnow.return_value = base_time
        limiter.record_upload()
        limiter.record_upload()
        assert limiter.can_upload() is False
    
    # Second window: T=6 to T=11
    with patch('app.services.rate_limiter.datetime') as mock_datetime:
        mock_datetime.utcnow.return_value = base_time + timedelta(minutes=6)
        assert limiter.can_upload() is True
        limiter.record_upload()
        limiter.record_upload()
        assert limiter.can_upload() is False
    
    # Third window: T=12 to T=17
    with patch('app.services.rate_limiter.datetime') as mock_datetime:
        mock_datetime.utcnow.return_value = base_time + timedelta(minutes=12)
        assert limiter.can_upload() is True
        limiter.record_upload()
        limiter.record_upload()
        assert limiter.can_upload() is False


def test_sliding_window_behavior():
    """Test that the window truly slides (not fixed intervals)"""
    limiter = RateLimiter(max_uploads=2, time_window_minutes=10)
    
    base_time = datetime(2024, 1, 1, 12, 0, 0)
    
    # Upload at T=0
    with patch('app.services.rate_limiter.datetime') as mock_datetime:
        mock_datetime.utcnow.return_value = base_time
        limiter.record_upload()
    
    # Upload at T=3
    with patch('app.services.rate_limiter.datetime') as mock_datetime:
        mock_datetime.utcnow.return_value = base_time + timedelta(minutes=3)
        limiter.record_upload()
        assert limiter.can_upload() is False
    
    # At T=10.5, first upload (T=0) has expired, but second (T=3) is still in window
    with patch('app.services.rate_limiter.datetime') as mock_datetime:
        mock_datetime.utcnow.return_value = base_time + timedelta(minutes=10, seconds=30)
        assert limiter.can_upload() is True
        limiter.record_upload()
        assert limiter.can_upload() is False
    
    # At T=13.5, second upload (T=3) has expired
    with patch('app.services.rate_limiter.datetime') as mock_datetime:
        mock_datetime.utcnow.return_value = base_time + timedelta(minutes=13, seconds=30)
        assert limiter.can_upload() is True
