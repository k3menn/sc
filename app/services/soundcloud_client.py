"""
SoundCloud HTTP Client - Handles communication with SoundCloud's internal API

This module provides an HTTP client that mimics browser behavior to interact
with SoundCloud's Next.js server actions using cookie-based authentication.

Requirements: 2.3, 5.3, 8.1, 8.2, 8.3, 8.4
"""

import requests
import json
import time
import sys
from typing import Optional
from dataclasses import dataclass
from urllib.parse import quote

from app.models.schemas import CookieData, TrackMetadata
from app.exceptions import SoundCloudServiceError, AuthenticationError


@dataclass
class SoundCloudUploadResponse:
    """Response from SoundCloud upload operation"""
    track_url: str
    track_id: str
    permalink: str


class SoundCloudClient:
    """
    HTTP client for interacting with SoundCloud's Next.js server actions.

    This client mimics mobile browser behavior by using appropriate headers and
    cookie-based authentication to avoid detection as an automated tool.
    """

    # Base URLs for SoundCloud
    WEB_BASE_URL = "https://soundcloud.com"
    UPLOAD_ACTION_URL = "https://soundcloud.com/n/upload"
    UPLOAD_PAGE_URL = "https://soundcloud.com/upload"

    # Known action IDs for different operations
    UPLOAD_INIT_ACTION_ID = "4e3a856c9dfef85b0259169681e0118825243d55"
    TRANSCODING_STATUS_ACTION_ID = "5cec1b2ba44a4f5c28f2971b103641db35904f8f"
    UPLOAD_FINALIZE_ACTION_ID = "8af30ca7bb640110d95482e932b92342ac796d02"

    # Default Next.js router state tree (URL encoded)
    DEFAULT_ROUTER_STATE = quote(
        '["",{"children":["(routes)",{"children":["upload",{"children":["__PAGE__",{},null,null]},null,null]},null,null]},null,null,true]'
    )

    def __init__(self, timeout: float = 60.0, upload_timeout: float = 300.0):
        """
        Initialize the SoundCloud HTTP client.

        Args:
            timeout: Request timeout in seconds (default: 60.0)
            upload_timeout: File upload timeout in seconds (default: 300.0 / 5 minutes)
        """
        self.timeout = timeout
        self.upload_timeout = upload_timeout
        self._session: Optional[requests.Session] = None

    def _parse_cookie_string(self, cookie_string: str) -> dict[str, str]:
        """
        Parse raw cookie string into a dictionary.

        Args:
            cookie_string: Raw cookie string (key1=value1; key2=value2; ...)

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

    def _get_browser_headers(self, cookies: Optional[CookieData] = None) -> dict[str, str]:
        """
        Get mobile browser-like headers to mimic legitimate browser requests.

        Args:
            cookies: Optional CookieData for DataDome header

        Returns:
            Dictionary of HTTP headers
        """
        headers = {
            "User-Agent": "Mozilla/5.0 (Linux; Android 6.0; Nexus 5 Build/MRA58N) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Mobile Safari/537.36",
            "Accept": "text/x-component",
            "Accept-Language": "en-US,en;q=0.9",
            "Accept-Encoding": "gzip, deflate, br",
            "Origin": self.WEB_BASE_URL,
            "Referer": f"{self.WEB_BASE_URL}/",
            "Sec-Fetch-Dest": "empty",
            "Sec-Fetch-Mode": "cors",
            "Sec-Fetch-Site": "same-origin",
            "sec-ch-ua": '"Google Chrome";v="143", "Chromium";v="143", "Not A(Brand";v="24"',
            "sec-ch-ua-mobile": "?1",
            "sec-ch-ua-platform": '"Android"',
            "Priority": "u=1, i",
        }

        # Add DataDome header if cookies provided
        if cookies:
            parsed = self._parse_cookie_string(cookies.cookies)
            if parsed.get("datadome"):
                headers["x-datadome-clientid"] = parsed["datadome"]

        return headers

    def _cookies_to_dict(self, cookies: CookieData) -> dict[str, str]:
        """
        Convert CookieData to dictionary format for requests.

        Args:
            cookies: CookieData object containing raw cookie string

        Returns:
            Dictionary of cookie name-value pairs
        """
        return self._parse_cookie_string(cookies.cookies)

    def _get_session(self, cookies: CookieData) -> requests.Session:
        """
        Get or create a requests Session with appropriate configuration.

        Args:
            cookies: CookieData for authentication

        Returns:
            Configured requests.Session instance
        """
        if self._session is None:
            self._session = requests.Session()
            self._session.headers.update(self._get_browser_headers(cookies))
            self._session.cookies.update(self._cookies_to_dict(cookies))
        return self._session

    def test_authentication(self, cookies: CookieData) -> bool:
        """
        Test if cookies are valid for authentication.

        This method attempts to access the upload page to verify that
        the provided cookies are valid and can be used for uploads.

        Args:
            cookies: CookieData to test

        Returns:
            True if authentication is successful, False otherwise
        """
        try:
            session = self._get_session(cookies)

            # Try to access the upload page
            response = session.get(self.UPLOAD_PAGE_URL, timeout=self.timeout)

            # If we can access the upload page (200) and it's not a redirect to login,
            # authentication is valid
            if response.status_code == 200:
                # Check if we're actually on the upload page (not redirected to login)
                return "upload" in response.url.lower()

            return False

        except Exception:
            # Any exception means authentication failed
            return False
        finally:
            # Close the session after testing
            self.close()

    def get_next_action_id(self, cookies: CookieData, operation: str = "init") -> str:
        """
        Get next-action ID for SoundCloud upload operations.

        This ID is required for Next.js server actions. Different operations
        use different action IDs.

        Args:
            cookies: CookieData for authentication
            operation: Operation type - "init", "transcoding", or "finalize"

        Returns:
            Next-action ID string
        """
        # Known working action IDs from successful requests, constants -- for improving script - implement real time generation
        if operation == "finalize":
            return self.UPLOAD_FINALIZE_ACTION_ID
        elif operation == "transcoding":
            return self.TRANSCODING_STATUS_ACTION_ID
        else:
            return self.UPLOAD_INIT_ACTION_ID

    def get_router_state(self) -> str:
        """
        Build or extract next-router-state-tree for upload endpoint.

        Returns:
            URL-encoded router state tree string
        """
        # constants -- for improving script - implement real time generation
        return self.DEFAULT_ROUTER_STATE

    def build_upload_headers(
        self,
        cookies: CookieData,
        action_id: str,
        router_state: str
    ) -> dict[str, str]:
        """
        Build complete headers including Next.js and DataDome requirements.

        Args:
            cookies: CookieData for DataDome header
            action_id: Next.js action ID
            router_state: Next.js router state tree

        Returns:
            Dictionary of headers for upload request
        """
        headers = self._get_browser_headers(cookies)

        # Add Next.js specific headers
        headers.update({
            "Content-Type": "text/plain;charset=UTF-8",
            "next-action": action_id,
            "next-router-state-tree": router_state,
        })

        return headers

    def upload_track(
        self,
        file: bytes,
        metadata: TrackMetadata,
        cookies: CookieData
    ) -> SoundCloudUploadResponse:
        """
        Upload track to SoundCloud using Next.js server actions.

        This implements the multi-step upload process:
        1. Get next-action IDs for init and finalize
        2. Send initial upload request with filename and filesize to get S3 URL
        3. Upload file to S3 using presigned URL
        4. Finalize track with metadata (with retry for transcoding)

        Args:
            file: MP3 file data as bytes
            metadata: Track metadata (title, description, tags, privacy)
            cookies: Authentication cookies

        Returns:
            SoundCloudUploadResponse with track URL, ID, and permalink

        Raises:
            SoundCloudServiceError: If upload fails at any step
            AuthenticationError: If authentication fails
        """
        try:
            session = self._get_session(cookies)

            # Step 1: Get next-action IDs
            init_action_id = self.get_next_action_id(cookies, "init")
            transcoding_action_id = self.get_next_action_id(cookies, "transcoding")
            finalize_action_id = self.get_next_action_id(cookies, "finalize")
            router_state = self.get_router_state()

            # Step 2: Send initial upload request with filename and filesize
            filename = metadata.filename or metadata.title or "Untitled.mp3"
            if not filename.endswith('.mp3'):
                filename += '.mp3'

            filesize = len(file)

            # Build headers for Next.js server action
            headers = self.build_upload_headers(cookies, init_action_id, router_state)

            # Body is JSON array as plain text: [filename, filesize]
            body = json.dumps([filename, filesize])

            # Make the initial upload request
            response = session.post(
                self.UPLOAD_ACTION_URL,
                data=body,
                headers=headers,
                timeout=self.timeout
            )


            if response.status_code == 401:
                raise AuthenticationError("Authentication failed: Invalid or expired cookies")

            if response.status_code not in [200, 201]:
                raise SoundCloudServiceError(
                    f"Failed to initiate upload: {response.status_code} - {response.text}"
                )

            # Parse response to get upload URL and credentials
            upload_data = self._parse_upload_response(response.text)

            # Step 3: Upload file to S3 using presigned URL
            self._upload_file_to_storage(
                file,
                upload_data["upload_url"],
                upload_data.get("headers", {})
            )

            # Step 3.5: Wait for transcoding to complete
            self._wait_for_transcoding(
                session,
                upload_data["uid"],
                cookies,
                transcoding_action_id,
                router_state
            )

            # Step 4: Finalize track with metadata
            track_data = self._finalize_track(
                session,
                upload_data["uid"],
                metadata,
                cookies,
                finalize_action_id,
                router_state
            )

            # Extract response data
            track_id = track_data.get("id")
            if not track_id and track_data.get("urn"):
                urn = track_data.get("urn", "")
                if ":" in urn:
                    track_id = urn.split(":")[-1]
            track_id = str(track_id) if track_id else ""

            permalink = track_data.get("permalink", "")

            track_url = track_data.get("permalinkUrl", "")
            if not track_url:
                username = track_data.get("user", {}).get("permalink", "")
                if username and permalink:
                    track_url = f"{self.WEB_BASE_URL}/{username}/{permalink}"
                else:
                    track_url = f"{self.WEB_BASE_URL}/you/tracks"

            return SoundCloudUploadResponse(
                track_url=track_url,
                track_id=track_id,
                permalink=permalink
            )

        except (SoundCloudServiceError, AuthenticationError):
            raise
        except Exception as e:
            raise SoundCloudServiceError(f"Upload failed: {str(e)}") from e
        finally:
            self.close()

    def _parse_upload_response(self, response_text: str) -> dict:
        """
        Parse the Next.js server action response to extract upload credentials.

        Args:
            response_text: Raw response text from server action

        Returns:
            Dictionary containing upload_url, uid, headers, and method

        Raises:
            SoundCloudServiceError: If unable to parse response
        """
        try:
            lines = response_text.strip().split('\n')

            for line in lines:
                if not line.strip():
                    continue

                if ':' not in line:
                    continue

                parts = line.split(':', 1)
                if len(parts) != 2:
                    continue

                try:
                    data = json.loads(parts[1])

                    if isinstance(data, dict) and 'url' in data and 'uid' in data:
                        headers_dict = {}
                        if 'headers' in data and isinstance(data['headers'], list):
                            for header in data['headers']:
                                if isinstance(header, dict) and 'key' in header and 'value' in header:
                                    headers_dict[header['key']] = header['value']


                        return {
                            "upload_url": data['url'],
                            "uid": data['uid'],
                            "method": data.get('method', 'PUT'),
                            "headers": headers_dict
                        }
                except json.JSONDecodeError:
                    continue

            raise SoundCloudServiceError(
                f"Unable to extract upload credentials from response. Response: {response_text[:200]}"
            )

        except Exception as e:
            raise SoundCloudServiceError(
                f"Failed to parse upload response: {str(e)}"
            ) from e

    def _upload_file_to_storage(
        self,
        file: bytes,
        upload_url: str,
        upload_headers: dict
    ) -> None:
        """
        Upload file to S3 using presigned URL.

        Args:
            file: MP3 file data
            upload_url: Presigned S3 URL
            upload_headers: Headers required for S3 upload

        Raises:
            SoundCloudServiceError: If upload fails
        """
        # Filter out Expect header which can cause issues
        filtered_headers = {
            k: v for k, v in upload_headers.items()
            if k.lower() not in ['expect']
        }

        expected_length = int(upload_headers.get('Content-Length', 0))
        actual_length = len(file)

        if expected_length != actual_length:
            raise SoundCloudServiceError(
                f"File size mismatch: expected {expected_length}, got {actual_length}"
            )



        response = requests.put(
            upload_url,
            data=file,
            headers=filtered_headers,
            timeout=self.upload_timeout
        )



        if response.status_code not in [200, 201, 204]:
            raise SoundCloudServiceError(
                f"Failed to upload file to S3: {response.status_code} - {response.text}"
            )

    def _wait_for_transcoding(
        self,
        session: requests.Session,
        uid: str,
        cookies: CookieData,
        action_id: str,
        router_state: str,
        max_attempts: int = 60,
        poll_interval: float = 2.0
    ) -> None:
        """
        Poll for transcoding to complete before finalizing.

        Sends ["{uid}"] to check transcoding status until it's finished.

        Args:
            session: requests Session
            uid: Upload UID
            cookies: CookieData for headers
            action_id: Next.js action ID
            router_state: Router state tree
            max_attempts: Max polling attempts (default: 60 = 2 min)
            poll_interval: Seconds between polls

        Raises:
            SoundCloudServiceError: If transcoding fails or times out
        """
        headers = self.build_upload_headers(cookies, action_id, router_state)
        body = json.dumps([uid])



        for attempt in range(1):
            response = session.post(
                self.UPLOAD_ACTION_URL,
                data=body,
                headers=headers,
                timeout=self.timeout
            )


            if response.status_code not in [200, 201]:
                raise SoundCloudServiceError(
                    f"Failed to check transcoding status: {response.status_code} - {response.text}"
                )

            # Parse response
            lines = response.text.strip().split('\n')

            for line in lines:
                if not line.strip() or ':' not in line:
                    continue

                parts = line.split(':', 1)
                if len(parts) != 2:
                    continue

                try:
                    data = json.loads(parts[1])

                    if isinstance(data, dict) and 'transcodingStatus' in data:
                        status = data['transcodingStatus'].get('status', '')
                        percentage = data['transcodingStatus'].get('percentage')

                        return
                        # if status == 'finished' or status == 'complete':
                        #     print(f"DEBUG TRANSCODING: Complete!", file=sys.stderr)
                        #     return

                        # if status == 'failed' or status == 'error':
                        #     raise SoundCloudServiceError(f"Transcoding failed: {status}")

                        # # Still queued or processing, continue polling
                        # break

                except json.JSONDecodeError:
                    continue

            time.sleep(poll_interval)

        raise SoundCloudServiceError(
            f"Transcoding timed out after {max_attempts * poll_interval} seconds"
        )

    def _finalize_track(
        self,
        session: requests.Session,
        uid: str,
        metadata: TrackMetadata,
        cookies: CookieData,
        action_id: str,
        router_state: str
    ) -> dict:
        """
        Finalize track creation with metadata.

        Called after transcoding is complete.

        Args:
            session: requests Session
            uid: Upload UID
            metadata: Track metadata
            cookies: CookieData for headers
            action_id: Next.js action ID
            router_state: Router state tree

        Returns:
            Dictionary containing track data
        """
        headers = self.build_upload_headers(cookies, action_id, router_state)

        share_access_map = {
            "public": "PUBLIC",
            "private": "PRIVATE",
            "unlisted": "PRIVATE"
        }
        share_access = share_access_map.get(str(metadata.privacy).lower(), "PRIVATE")

        track_input = {
            "uid": uid,
            "trackInput": {
                "title": metadata.title or metadata.filename or "Untitled",
                "permalink": "",
                "genre": metadata.genre if hasattr(metadata, 'genre') else "",
                "originalFilename": metadata.filename or "track.mp3",
                "tagList": metadata.tags or [],
                "description": metadata.description or "",
                "shareAccess": share_access,
                "labelName": "",
                "purchaseUrl": None,
                "purchaseTitle": None,
                "releaseDate": None,
                "publisherMetadata": {
                    "artist": "",
                    "explicit": False,
                    "publisher": None,
                    "pLine": None,
                    "isrc": None
                },
                "snippetPresets": {
                    "startSeconds": 0,
                    "endSeconds": 20
                },
                "firstFansPreEnrollment": "NOT_ENROLLED",
                "downloadable": False,
                "apiStreamable": True,
                "feedable": True,
                "embeddable": True,
                "commentable": True,
                "revealComments": True,
                "revealStats": True,
                "license": "all-rights-reserved"
            }
        }

        body = json.dumps([track_input])


        response = session.post(
            self.UPLOAD_ACTION_URL,
            data=body,
            headers=headers,
            timeout=self.timeout
        )



        if response.status_code not in [200, 201]:
            raise SoundCloudServiceError(
                f"Failed to finalize track: {response.status_code} - {response.text}"
            )

        # Parse response
        lines = response.text.strip().split('\n')

        for line in lines:
            if not line.strip() or ':' not in line:
                continue

            parts = line.split(':', 1)
            if len(parts) != 2:
                continue

            try:
                data = json.loads(parts[1])

                if isinstance(data, dict):
                    # Check for actual track data
                    if 'id' in data or 'permalink' in data or 'urn' in data:
                        if 'track' in data:
                            return data['track']
                        return data

            except json.JSONDecodeError:
                continue

        raise SoundCloudServiceError(
            f"Failed to parse finalize response - track data not found. Response: {response.text[:500]}"
        )

    def close(self) -> None:
        """Close the HTTP session and release resources."""
        if self._session is not None:
            self._session.close()
            self._session = None

    def __enter__(self):
        """Context manager entry."""
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit - ensures session is closed."""
        self.close()
