"""
Rate Limiter - Manages upload rate limiting to prevent account bans

This module implements time-window based rate limiting to ensure uploads
respect SoundCloud's rate limits and mimic human behavior.

Requirements: 5.1, 5.2
"""

from datetime import datetime, timedelta
from typing import List, Optional
from collections import deque

from app.exceptions import RateLimitError
from app.config import Config


class RateLimiter:
    """
    Manages upload rate limiting using a sliding time window.
    
    Tracks upload timestamps and enforces limits to prevent triggering
    SoundCloud's anti-bot measures. Default configuration allows 5 uploads
    per 10-minute window.
    """
    
    def __init__(self, max_uploads: Optional[int] = None, time_window_minutes: Optional[int] = None):
        """
        Initialize the RateLimiter.
        
        Args:
            max_uploads: Maximum number of uploads allowed in the time window (defaults to config)
            time_window_minutes: Time window duration in minutes (defaults to config)
        """
        self.max_uploads = max_uploads if max_uploads is not None else Config.RATE_LIMIT_MAX_UPLOADS
        self.time_window = timedelta(minutes=time_window_minutes if time_window_minutes is not None else Config.RATE_LIMIT_WINDOW_MINUTES)
        self._upload_timestamps: deque[datetime] = deque()
    
    def can_upload(self) -> bool:
        """
        Check if upload is allowed based on rate limits.
        
        Removes expired timestamps from the tracking window and checks
        if the current upload count is below the limit.
        
        Returns:
            True if upload is allowed, False if rate limit would be exceeded
        """
        self._clean_expired_timestamps()
        return len(self._upload_timestamps) < self.max_uploads
    
    def record_upload(self) -> None:
        """
        Record an upload attempt with current timestamp.
        
        Should be called after a successful upload to track it against
        the rate limit.
        """
        self._clean_expired_timestamps()
        self._upload_timestamps.append(datetime.utcnow())
    
    def get_next_available_time(self) -> datetime:
        """
        Get the next time an upload will be allowed.
        
        If uploads are currently allowed, returns the current time.
        Otherwise, returns the time when the oldest upload in the window
        will expire, allowing a new upload.
        
        Returns:
            datetime when next upload will be allowed
        """
        self._clean_expired_timestamps()
        
        # If we're under the limit, upload is available now
        if len(self._upload_timestamps) < self.max_uploads:
            return datetime.utcnow()
        
        # Otherwise, return when the oldest timestamp will expire
        oldest_timestamp = self._upload_timestamps[0]
        return oldest_timestamp + self.time_window
    
    def _clean_expired_timestamps(self) -> None:
        """
        Remove timestamps that have fallen outside the time window.
        
        This maintains the sliding window by removing old entries that
        no longer count against the rate limit.
        """
        current_time = datetime.utcnow()
        cutoff_time = current_time - self.time_window
        
        # Remove timestamps older than the cutoff
        while self._upload_timestamps and self._upload_timestamps[0] < cutoff_time:
            self._upload_timestamps.popleft()
