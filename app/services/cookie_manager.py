"""
Cookie Manager - Secure storage and retrieval of SoundCloud authentication cookies

This module provides encrypted storage for SoundCloud authentication cookies,
ensuring secure persistence across API requests.

Requirements: 1.1, 1.2, 1.4
"""

import json
import os
from pathlib import Path
from typing import Optional
from datetime import datetime
from cryptography.fernet import Fernet

from app.models.schemas import CookieData
from app.exceptions import CookieValidationError
from app.config import Config


class CookieManager:
    """
    Manages secure storage and retrieval of SoundCloud authentication cookies.
    
    Cookies are encrypted using Fernet symmetric encryption and stored in a local
    JSON file. The encryption key is generated once and stored separately.
    """
    
    def __init__(self, storage_path: Optional[str] = None, key_path: Optional[str] = None):
        """
        Initialize the CookieManager.

        Args:
            storage_path: Path to the encrypted cookie storage file (defaults to config)
            key_path: Path to the encryption key file (defaults to config)
        """
        self.storage_path = Path(storage_path) if storage_path else Config.get_cookie_data_path()
        self.key_path = Path(key_path) if key_path else Config.get_cookie_key_path()
        self._cipher = self._get_or_create_cipher()
    
    def _get_or_create_cipher(self) -> Fernet:
        """
        Get existing encryption cipher or create a new one.
        
        Returns:
            Fernet cipher instance for encryption/decryption
        """
        if self.key_path.exists():
            # Load existing key
            with open(self.key_path, 'rb') as key_file:
                key = key_file.read()
        else:
            # Generate new key
            key = Fernet.generate_key()
            # Ensure parent directory exists
            self.key_path.parent.mkdir(parents=True, exist_ok=True)
            # Store key securely
            with open(self.key_path, 'wb') as key_file:
                key_file.write(key)
            # Set restrictive permissions (owner read/write only)
            os.chmod(self.key_path, 0o600)
        
        return Fernet(key)
    
    def parse_cookie_string(self, cookie_string: str) -> dict[str, str]:
        """
        Parse raw cookie string into a dictionary.

        Args:
            cookie_string: Raw cookie string from browser (key1=value1; key2=value2; ...)

        Returns:
            Dictionary of cookie name to value
        """
        cookies = {}
        for part in cookie_string.split(';'):
            part = part.strip()
            if '=' in part:
                key, value = part.split('=', 1)
                cookies[key.strip()] = value.strip()
        return cookies

    def store_cookies(self, cookies: CookieData) -> None:
        """
        Store cookies securely with encryption.

        Args:
            cookies: CookieData object containing raw cookie string

        Raises:
            CookieValidationError: If cookies fail validation
        """
        # Validate cookies before storing
        if not self.validate_cookies(cookies):
            raise CookieValidationError("Invalid cookie data: missing oauth_token")

        # Prepare data for storage - store the raw string
        storage_data = {
            "cookies": cookies.cookies,
            "created_at": datetime.utcnow().isoformat(),
            "last_used": datetime.utcnow().isoformat()
        }

        # Serialize to JSON
        json_data = json.dumps(storage_data)

        # Encrypt the data
        encrypted_data = self._cipher.encrypt(json_data.encode('utf-8'))

        # Ensure parent directory exists
        self.storage_path.parent.mkdir(parents=True, exist_ok=True)

        # Write encrypted data to file
        with open(self.storage_path, 'wb') as storage_file:
            storage_file.write(encrypted_data)

        # Set restrictive permissions (owner read/write only)
        os.chmod(self.storage_path, 0o600)
    
    def get_cookies(self) -> Optional[CookieData]:
        """
        Retrieve stored cookies with decryption.

        Returns:
            CookieData object if cookies exist and are valid, None otherwise
        """
        if not self.storage_path.exists():
            return None

        try:
            # Read encrypted data
            with open(self.storage_path, 'rb') as storage_file:
                encrypted_data = storage_file.read()

            # Decrypt the data
            decrypted_data = self._cipher.decrypt(encrypted_data)

            # Parse JSON
            storage_data = json.loads(decrypted_data.decode('utf-8'))

            # Extract cookie string
            cookie_string = storage_data.get("cookies")
            if not cookie_string:
                return None

            # Create CookieData object
            cookies = CookieData(cookies=cookie_string)

            # Update last_used timestamp
            storage_data["last_used"] = datetime.utcnow().isoformat()

            # Re-encrypt and save updated data
            json_data = json.dumps(storage_data)
            encrypted_data = self._cipher.encrypt(json_data.encode('utf-8'))
            with open(self.storage_path, 'wb') as storage_file:
                storage_file.write(encrypted_data)

            return cookies

        except Exception:
            # If decryption or parsing fails, return None
            # This handles corrupted files, invalid encryption, etc.
            return None
    
    def validate_cookies(self, cookies: CookieData) -> bool:
        """
        Validate cookie format and required fields.

        Args:
            cookies: CookieData object to validate

        Returns:
            True if cookies are valid, False otherwise
        """
        try:
            if not cookies.cookies or not cookies.cookies.strip():
                return False

            # Parse the cookie string and check for oauth_token
            parsed = self.parse_cookie_string(cookies.cookies)
            if not parsed.get("oauth_token"):
                return False

            return True

        except Exception:
            return False

    def get_cookie_header(self) -> Optional[str]:
        """
        Get the raw cookie string for use in HTTP headers.

        Returns:
            Raw cookie string or None if no cookies stored
        """
        cookies = self.get_cookies()
        if cookies:
            return cookies.cookies
        return None
    
    def clear_cookies(self) -> None:
        """
        Clear stored cookies by removing the storage file.
        """
        if self.storage_path.exists():
            self.storage_path.unlink()
