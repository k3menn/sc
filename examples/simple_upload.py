#!/usr/bin/env python3
"""
Simple SoundCloud Upload Example

This script demonstrates how to use the SoundCloud Upload API
to upload a single MP3 file with metadata.

Usage:
    python simple_upload.py /path/to/track.mp3
"""

import sys
import requests
from pathlib import Path


# Configuration
API_BASE_URL = "http://localhost:8000"

# Your SoundCloud cookies (copy full cookie string from browser Developer Tools)
# Go to Network tab, click any request, find "Cookie" header and copy the value
COOKIES = "oauth_token=1-123456-789012345-AbCdEfGhIjKlMn; datadome=xyz123; sc_tracking_anonymous_id=%22uuid%22"


def store_cookies():
    """Store authentication cookies with the API."""
    print("📝 Storing authentication cookies...")

    response = requests.post(
        f"{API_BASE_URL}/api/auth/cookies",
        json={"cookies": COOKIES}
    )
    
    if response.status_code == 200:
        result = response.json()
        if result.get("success"):
            print("✅ Cookies stored successfully")
            return True
        else:
            print(f"❌ Failed to store cookies: {result.get('message')}")
            return False
    else:
        print(f"❌ HTTP Error {response.status_code}: {response.text}")
        return False


def check_health():
    """Check if the API is healthy and authenticated."""
    print("🏥 Checking API health...")
    
    response = requests.get(f"{API_BASE_URL}/api/health")
    
    if response.status_code == 200:
        result = response.json()
        print(f"✅ Status: {result.get('status')}")
        print(f"✅ Authenticated: {result.get('authenticated')}")
        return result.get("authenticated", False)
    else:
        print(f"❌ Health check failed: {response.status_code}")
        return False


def upload_track(file_path: str, title: str = None, description: str = None, 
                 tags: str = None, privacy: str = "public"):
    """
    Upload a track to SoundCloud.
    
    Args:
        file_path: Path to the MP3 file
        title: Track title (optional, defaults to filename)
        description: Track description (optional)
        tags: Comma-separated tags (optional)
        privacy: "public", "private", or "unlisted" (default: "public")
    
    Returns:
        dict: Upload result with track_url and track_id
    """
    file_path = Path(file_path)
    
    if not file_path.exists():
        print(f"❌ File not found: {file_path}")
        return None
    
    if not file_path.suffix.lower() == ".mp3":
        print(f"⚠️  Warning: File doesn't have .mp3 extension")
    
    print(f"🎵 Uploading: {file_path.name}")
    print(f"   Size: {file_path.stat().st_size / (1024*1024):.2f} MB")
    
    # Prepare the upload
    with open(file_path, "rb") as f:
        files = {"file": (file_path.name, f, "audio/mpeg")}
        
        data = {}
        if title:
            data["title"] = title
        if description:
            data["description"] = description
        if tags:
            data["tags"] = tags
        if privacy:
            data["privacy"] = privacy
        
        # Upload the file
        response = requests.post(
            f"{API_BASE_URL}/api/upload",
            files=files,
            data=data
        )
    
    if response.status_code == 200:
        result = response.json()
        if result.get("success"):
            print("✅ Upload successful!")
            print(f"   Track URL: {result.get('track_url')}")
            print(f"   Track ID: {result.get('track_id')}")
            return result
        else:
            print(f"❌ Upload failed: {result.get('message')}")
            if "error" in result:
                print(f"   Error: {result['error'].get('message')}")
            return None
    else:
        print(f"❌ HTTP Error {response.status_code}")
        try:
            error_data = response.json()
            if "error" in error_data:
                print(f"   {error_data['error'].get('message')}")
        except:
            print(f"   {response.text}")
        return None


def main():
    """Main function."""
    if len(sys.argv) < 2:
        print("Usage: python simple_upload.py <path-to-mp3-file>")
        print("\nExample:")
        print("  python simple_upload.py my_track.mp3")
        sys.exit(1)
    
    file_path = sys.argv[1]
    
    print("=" * 60)
    print("SoundCloud Upload API - Simple Upload Example")
    print("=" * 60)
    print()
    
    # Step 1: Store cookies
    if not store_cookies():
        print("\n❌ Failed to store cookies. Please check your credentials.")
        sys.exit(1)
    
    print()
    
    # Step 2: Check health
    if not check_health():
        print("\n❌ API is not authenticated. Please check your cookies.")
        sys.exit(1)
    
    print()
    
    # Step 3: Upload the track
    result = upload_track(
        file_path=file_path,
        title=None,  # Will use filename
        description="Uploaded via SoundCloud Upload API",
        tags="api,automated",
        privacy="public"
    )
    
    if result:
        print("\n🎉 All done!")
    else:
        print("\n❌ Upload failed. Check the errors above.")
        sys.exit(1)


if __name__ == "__main__":
    main()
