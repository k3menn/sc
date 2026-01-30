"""Property-based tests for Cookie Manager

Feature: soundcloud-upload-api, Property 1: Cookie Storage and Reuse
Feature: soundcloud-upload-api, Property 2: Invalid Cookie Rejection
Validates: Requirements 1.1, 1.2, 1.3
"""

import pytest
import tempfile
import os
from pathlib import Path
from hypothesis import given, strategies as st, settings

from app.models.schemas import CookieData
from app.services.cookie_manager import CookieManager


# Strategy for generating valid cookie tokens
token_strategy = st.text(min_size=1, max_size=200, alphabet=st.characters(
    blacklist_categories=('Cs', 'Cc'),  # Exclude surrogates and control characters
    blacklist_characters='\x00'
)).filter(lambda x: x.strip())  # Ensure non-empty after stripping

# Strategy for generating cookie dictionaries
cookie_dict_strategy = st.dictionaries(
    keys=st.text(min_size=1, max_size=50, alphabet=st.characters(
        whitelist_categories=('L', 'N'),  # Letters and numbers
    )),
    values=st.text(min_size=0, max_size=100),
    min_size=0,
    max_size=10
)


@settings(max_examples=100)
@given(
    oauth_token=token_strategy,
    sc_anonymous_id=token_strategy,
    datadome=token_strategy,
    other_cookies=cookie_dict_strategy
)
def test_cookie_storage_and_reuse_property(
    oauth_token: str,
    sc_anonymous_id: str,
    datadome: str,
    other_cookies: dict[str, str]
):
    """
    Property 1: Cookie Storage and Reuse
    
    For any valid cookie data, storing cookies then making subsequent upload requests
    should use the same stored cookies without requiring re-authentication.
    
    Validates: Requirements 1.1, 1.2
    """
    # Create temporary files for this test
    with tempfile.TemporaryDirectory() as tmpdir:
        storage_path = os.path.join(tmpdir, "cookies.enc")
        key_path = os.path.join(tmpdir, "cookie.key")
        
        # Create cookie manager
        manager = CookieManager(storage_path=storage_path, key_path=key_path)
        
        # Create cookie data
        original_cookies = CookieData(
            oauth_token=oauth_token,
            sc_anonymous_id=sc_anonymous_id,
            datadome=datadome,
            other_cookies=other_cookies
        )
        
        # Store cookies
        manager.store_cookies(original_cookies)
        
        # Verify storage file was created
        assert Path(storage_path).exists(), "Cookie storage file should be created"
        
        # Retrieve cookies
        retrieved_cookies = manager.get_cookies()
        
        # Verify cookies were retrieved successfully
        assert retrieved_cookies is not None, "Cookies should be retrievable after storage"
        
        # Verify cookie data matches (round-trip property)
        assert retrieved_cookies.oauth_token == original_cookies.oauth_token.strip()
        assert retrieved_cookies.sc_anonymous_id == original_cookies.sc_anonymous_id.strip()
        assert retrieved_cookies.datadome == original_cookies.datadome.strip()
        assert retrieved_cookies.other_cookies == original_cookies.other_cookies
        
        # Verify cookies can be retrieved multiple times (reuse)
        retrieved_again = manager.get_cookies()
        assert retrieved_again is not None, "Cookies should be reusable"
        assert retrieved_again.oauth_token == original_cookies.oauth_token.strip()
        assert retrieved_again.sc_anonymous_id == original_cookies.sc_anonymous_id.strip()
        assert retrieved_again.datadome == original_cookies.datadome.strip()
        
        # Create a new manager instance with same paths (simulating restart)
        new_manager = CookieManager(storage_path=storage_path, key_path=key_path)
        
        # Verify cookies persist across manager instances
        persisted_cookies = new_manager.get_cookies()
        assert persisted_cookies is not None, "Cookies should persist across manager instances"
        assert persisted_cookies.oauth_token == original_cookies.oauth_token.strip()
        assert persisted_cookies.sc_anonymous_id == original_cookies.sc_anonymous_id.strip()
        assert persisted_cookies.datadome == original_cookies.datadome.strip()


def test_cookie_storage_basic_example():
    """Basic example test for cookie storage and retrieval"""
    with tempfile.TemporaryDirectory() as tmpdir:
        storage_path = os.path.join(tmpdir, "cookies.enc")
        key_path = os.path.join(tmpdir, "cookie.key")
        
        manager = CookieManager(storage_path=storage_path, key_path=key_path)
        
        # Store cookies
        cookies = CookieData(
            oauth_token="test_oauth_token_123",
            sc_anonymous_id="test_anonymous_id_456",
            datadome="test_datadome_token_789",
            other_cookies={"session": "abc123"}
        )
        manager.store_cookies(cookies)
        
        # Retrieve cookies
        retrieved = manager.get_cookies()
        
        assert retrieved is not None
        assert retrieved.oauth_token == "test_oauth_token_123"
        assert retrieved.sc_anonymous_id == "test_anonymous_id_456"
        assert retrieved.datadome == "test_datadome_token_789"
        assert retrieved.other_cookies == {"session": "abc123"}


def test_cookie_storage_empty_file():
    """Test that get_cookies returns None when no cookies are stored"""
    with tempfile.TemporaryDirectory() as tmpdir:
        storage_path = os.path.join(tmpdir, "cookies.enc")
        key_path = os.path.join(tmpdir, "cookie.key")
        
        manager = CookieManager(storage_path=storage_path, key_path=key_path)
        
        # Try to retrieve cookies when none are stored
        retrieved = manager.get_cookies()
        
        assert retrieved is None


def test_cookie_clear():
    """Test that clear_cookies removes stored cookies"""
    with tempfile.TemporaryDirectory() as tmpdir:
        storage_path = os.path.join(tmpdir, "cookies.enc")
        key_path = os.path.join(tmpdir, "cookie.key")
        
        manager = CookieManager(storage_path=storage_path, key_path=key_path)
        
        # Store cookies
        cookies = CookieData(
            oauth_token="test_token",
            sc_anonymous_id="test_id",
            datadome="test_datadome",
            other_cookies={}
        )
        manager.store_cookies(cookies)
        
        # Verify cookies are stored
        assert manager.get_cookies() is not None
        
        # Clear cookies
        manager.clear_cookies()
        
        # Verify cookies are gone
        assert manager.get_cookies() is None



# Strategy for generating invalid tokens (empty or whitespace-only)
invalid_token_strategy = st.one_of(
    st.just(""),  # Empty string
    st.text(min_size=1, max_size=50, alphabet=st.characters(
        whitelist_categories=('Z',),  # Only whitespace
    )),
    st.just("   "),  # Spaces
    st.just("\t\n"),  # Tabs and newlines
)


@settings(max_examples=100)
@given(
    oauth_token=st.one_of(invalid_token_strategy, token_strategy),
    sc_anonymous_id=st.one_of(invalid_token_strategy, token_strategy),
    datadome=st.one_of(invalid_token_strategy, token_strategy),
    other_cookies=cookie_dict_strategy
)
def test_invalid_cookie_rejection_property(
    oauth_token: str,
    sc_anonymous_id: str,
    datadome: str,
    other_cookies: dict[str, str]
):
    """
    Property 2: Invalid Cookie Rejection
    
    For any invalid or malformed cookie data, the validation function should
    reject it and return an appropriate error.
    
    Validates: Requirements 1.3
    """
    with tempfile.TemporaryDirectory() as tmpdir:
        storage_path = os.path.join(tmpdir, "cookies.enc")
        key_path = os.path.join(tmpdir, "cookie.key")
        
        manager = CookieManager(storage_path=storage_path, key_path=key_path)
        
        # Determine if the cookie data should be valid
        oauth_valid = oauth_token and oauth_token.strip()
        sc_id_valid = sc_anonymous_id and sc_anonymous_id.strip()
        datadome_valid = datadome and datadome.strip()
        should_be_valid = oauth_valid and sc_id_valid and datadome_valid
        
        try:
            # Try to create cookie data
            cookies = CookieData(
                oauth_token=oauth_token,
                sc_anonymous_id=sc_anonymous_id,
                datadome=datadome,
                other_cookies=other_cookies
            )
            
            # If we got here, Pydantic validation passed
            # Now test the manager's validation
            is_valid = manager.validate_cookies(cookies)
            
            if should_be_valid:
                # Valid cookies should pass validation
                assert is_valid, f"Valid cookies should pass validation: oauth={oauth_token!r}, sc_id={sc_anonymous_id!r}, datadome={datadome!r}"
                
                # Should be able to store valid cookies
                manager.store_cookies(cookies)
                
                # Should be able to retrieve them
                retrieved = manager.get_cookies()
                assert retrieved is not None, "Valid cookies should be retrievable"
            else:
                # Invalid cookies should fail validation
                assert not is_valid, f"Invalid cookies should fail validation: oauth={oauth_token!r}, sc_id={sc_anonymous_id!r}, datadome={datadome!r}"
                
                # Attempting to store invalid cookies should raise an error
                with pytest.raises(ValueError, match="Invalid cookie data"):
                    manager.store_cookies(cookies)
                    
        except ValueError as e:
            # Pydantic validation failed - this is expected for invalid data
            # Verify the error is about empty fields
            error_msg = str(e)
            assert "cannot be empty" in error_msg or "validation error" in error_msg.lower(), \
                f"Expected validation error for empty fields, got: {error_msg}"
            
            # This is the correct behavior for invalid cookies
            assert not should_be_valid, "Pydantic should only reject invalid cookies"


def test_invalid_cookie_empty_oauth_token():
    """Test that empty oauth_token is rejected"""
    with tempfile.TemporaryDirectory() as tmpdir:
        storage_path = os.path.join(tmpdir, "cookies.enc")
        key_path = os.path.join(tmpdir, "cookie.key")
        
        manager = CookieManager(storage_path=storage_path, key_path=key_path)
        
        # Try to create cookies with empty oauth_token
        # Pydantic raises ValidationError for empty strings
        from pydantic import ValidationError
        with pytest.raises(ValidationError):
            CookieData(
                oauth_token="",
                sc_anonymous_id="valid_id",
                datadome="valid_datadome",
                other_cookies={}
            )


def test_invalid_cookie_empty_sc_anonymous_id():
    """Test that empty sc_anonymous_id is rejected"""
    with tempfile.TemporaryDirectory() as tmpdir:
        storage_path = os.path.join(tmpdir, "cookies.enc")
        key_path = os.path.join(tmpdir, "cookie.key")
        
        manager = CookieManager(storage_path=storage_path, key_path=key_path)
        
        # Try to create cookies with empty sc_anonymous_id
        # Pydantic raises ValidationError for empty strings
        from pydantic import ValidationError
        with pytest.raises(ValidationError):
            CookieData(
                oauth_token="valid_token",
                sc_anonymous_id="",
                datadome="valid_datadome",
                other_cookies={}
            )


def test_invalid_cookie_whitespace_only():
    """Test that whitespace-only tokens are rejected"""
    with tempfile.TemporaryDirectory() as tmpdir:
        storage_path = os.path.join(tmpdir, "cookies.enc")
        key_path = os.path.join(tmpdir, "cookie.key")
        
        manager = CookieManager(storage_path=storage_path, key_path=key_path)
        
        # Try to create cookies with whitespace-only oauth_token
        with pytest.raises(ValueError, match="cannot be empty"):
            CookieData(
                oauth_token="   ",
                sc_anonymous_id="valid_id",
                datadome="valid_datadome",
                other_cookies={}
            )


def test_corrupted_cookie_file():
    """Test that corrupted cookie files are handled gracefully"""
    with tempfile.TemporaryDirectory() as tmpdir:
        storage_path = os.path.join(tmpdir, "cookies.enc")
        key_path = os.path.join(tmpdir, "cookie.key")
        
        manager = CookieManager(storage_path=storage_path, key_path=key_path)
        
        # Write corrupted data to the storage file
        Path(storage_path).write_bytes(b"corrupted data that is not encrypted")
        
        # get_cookies should return None for corrupted files
        retrieved = manager.get_cookies()
        assert retrieved is None, "Corrupted cookie files should return None"
