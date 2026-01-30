#!/usr/bin/env python3
"""
Bulk SoundCloud Upload Example

This script demonstrates how to upload multiple MP3 files to SoundCloud
with automatic rate limiting and error handling.

Usage:
    python bulk_upload.py /path/to/music/folder
    python bulk_upload.py track1.mp3 track2.mp3 track3.mp3
"""

import sys
import time
import requests
from pathlib import Path
from typing import List, Dict, Optional
from datetime import datetime


# Configuration
API_BASE_URL = "http://localhost:8000"

# Your SoundCloud cookies (copy full cookie string from browser Developer Tools)
# Go to Network tab, click any request, find "Cookie" header and copy the value
COOKIES = "oauth_token=1-123456-789012345-AbCdEfGhIjKlMn; datadome=xyz123; sc_tracking_anonymous_id=%22uuid%22"

# Upload settings
DEFAULT_PRIVACY = "public"  # "public", "private", or "unlisted"
DEFAULT_TAGS = "api,automated,bulk-upload"
RETRY_DELAY = 60  # seconds to wait on rate limit
MAX_RETRIES = 3


class BulkUploader:
    """Handles bulk uploads with rate limiting and error handling."""
    
    def __init__(self, base_url: str = API_BASE_URL):
        self.base_url = base_url
        self.uploaded = []
        self.failed = []
        self.skipped = []
    
    def store_cookies(self, cookies: str) -> bool:
        """Store authentication cookies."""
        print("📝 Storing authentication cookies...")

        try:
            response = requests.post(
                f"{self.base_url}/api/auth/cookies",
                json={"cookies": cookies},
                timeout=10
            )
            
            if response.status_code == 200:
                result = response.json()
                if result.get("success"):
                    print("✅ Cookies stored successfully\n")
                    return True
            
            print(f"❌ Failed to store cookies: {response.text}\n")
            return False
        except Exception as e:
            print(f"❌ Error storing cookies: {e}\n")
            return False
    
    def upload_file(self, file_path: Path, metadata: Optional[Dict] = None) -> bool:
        """
        Upload a single file.
        
        Args:
            file_path: Path to the MP3 file
            metadata: Optional metadata dict with title, description, tags, privacy
        
        Returns:
            bool: True if upload succeeded
        """
        metadata = metadata or {}
        
        print(f"🎵 Uploading: {file_path.name}")
        print(f"   Size: {file_path.stat().st_size / (1024*1024):.2f} MB")
        
        try:
            with open(file_path, "rb") as f:
                files = {"file": (file_path.name, f, "audio/mpeg")}
                
                data = {
                    "title": metadata.get("title", file_path.stem),
                    "description": metadata.get("description", ""),
                    "tags": metadata.get("tags", DEFAULT_TAGS),
                    "privacy": metadata.get("privacy", DEFAULT_PRIVACY)
                }
                
                response = requests.post(
                    f"{self.base_url}/api/upload",
                    files=files,
                    data=data,
                    timeout=300  # 5 minutes timeout for large files
                )
            
            if response.status_code == 200:
                result = response.json()
                if result.get("success"):
                    print(f"✅ Success! Track URL: {result.get('track_url')}\n")
                    self.uploaded.append({
                        "file": file_path.name,
                        "url": result.get("track_url"),
                        "id": result.get("track_id")
                    })
                    return True
            
            elif response.status_code == 429:
                print(f"⏳ Rate limit exceeded. Will retry later...\n")
                return False
            
            # Other errors
            print(f"❌ Upload failed: {response.status_code}")
            try:
                error_data = response.json()
                if "error" in error_data:
                    print(f"   {error_data['error'].get('message')}\n")
            except:
                print(f"   {response.text}\n")
            
            self.failed.append({
                "file": file_path.name,
                "error": f"HTTP {response.status_code}"
            })
            return False
            
        except Exception as e:
            print(f"❌ Error: {e}\n")
            self.failed.append({
                "file": file_path.name,
                "error": str(e)
            })
            return False
    
    def upload_with_retry(self, file_path: Path, metadata: Optional[Dict] = None) -> bool:
        """Upload with automatic retry on rate limit."""
        for attempt in range(MAX_RETRIES):
            success = self.upload_file(file_path, metadata)
            
            if success:
                return True
            
            # Check if we should retry (rate limit)
            if attempt < MAX_RETRIES - 1:
                print(f"⏳ Waiting {RETRY_DELAY} seconds before retry...")
                time.sleep(RETRY_DELAY)
                print(f"🔄 Retry attempt {attempt + 2}/{MAX_RETRIES}\n")
            
        return False
    
    def upload_batch(self, files: List[Path], delay_between: int = 5):
        """
        Upload multiple files with delays between uploads.
        
        Args:
            files: List of file paths to upload
            delay_between: Seconds to wait between uploads
        """
        total = len(files)
        
        print(f"📦 Starting bulk upload of {total} files")
        print(f"   Delay between uploads: {delay_between}s")
        print("=" * 60)
        print()
        
        for i, file_path in enumerate(files, 1):
            print(f"[{i}/{total}] ", end="")
            
            # Upload the file
            self.upload_with_retry(file_path)
            
            # Wait between uploads (except for the last one)
            if i < total:
                print(f"⏳ Waiting {delay_between}s before next upload...")
                time.sleep(delay_between)
                print()
    
    def print_summary(self):
        """Print upload summary."""
        print("=" * 60)
        print("📊 Upload Summary")
        print("=" * 60)
        print(f"✅ Successful: {len(self.uploaded)}")
        print(f"❌ Failed: {len(self.failed)}")
        print(f"⏭️  Skipped: {len(self.skipped)}")
        print()
        
        if self.uploaded:
            print("✅ Successfully uploaded:")
            for item in self.uploaded:
                print(f"   • {item['file']}")
                print(f"     {item['url']}")
            print()
        
        if self.failed:
            print("❌ Failed uploads:")
            for item in self.failed:
                print(f"   • {item['file']}: {item['error']}")
            print()
        
        if self.skipped:
            print("⏭️  Skipped files:")
            for item in self.skipped:
                print(f"   • {item['file']}: {item['reason']}")
            print()


def find_mp3_files(path: Path) -> List[Path]:
    """Find all MP3 files in a directory or return single file."""
    if path.is_file():
        if path.suffix.lower() == ".mp3":
            return [path]
        else:
            print(f"⚠️  Warning: {path} is not an MP3 file")
            return []
    
    elif path.is_dir():
        mp3_files = sorted(path.glob("*.mp3"))
        print(f"📁 Found {len(mp3_files)} MP3 files in {path}")
        return mp3_files
    
    else:
        print(f"❌ Path not found: {path}")
        return []


def main():
    """Main function."""
    if len(sys.argv) < 2:
        print("Usage:")
        print("  python bulk_upload.py <folder-path>")
        print("  python bulk_upload.py <file1.mp3> <file2.mp3> ...")
        print("\nExamples:")
        print("  python bulk_upload.py ./music")
        print("  python bulk_upload.py track1.mp3 track2.mp3 track3.mp3")
        sys.exit(1)
    
    print("=" * 60)
    print("SoundCloud Upload API - Bulk Upload Example")
    print("=" * 60)
    print()
    
    # Collect all MP3 files
    all_files = []
    for arg in sys.argv[1:]:
        path = Path(arg)
        files = find_mp3_files(path)
        all_files.extend(files)
    
    if not all_files:
        print("❌ No MP3 files found to upload")
        sys.exit(1)
    
    print(f"\n📋 Total files to upload: {len(all_files)}")
    print()
    
    # Confirm with user
    response = input("Continue with upload? (y/n): ")
    if response.lower() != 'y':
        print("❌ Upload cancelled")
        sys.exit(0)
    
    print()
    
    # Initialize uploader
    uploader = BulkUploader()
    
    # Store cookies
    if not uploader.store_cookies(COOKIES):
        print("❌ Failed to authenticate. Please check your cookies.")
        sys.exit(1)
    
    # Upload all files
    start_time = datetime.now()
    uploader.upload_batch(all_files, delay_between=5)
    end_time = datetime.now()
    
    # Print summary
    uploader.print_summary()
    
    duration = (end_time - start_time).total_seconds()
    print(f"⏱️  Total time: {duration:.1f} seconds")
    print(f"📈 Average: {duration/len(all_files):.1f} seconds per file")
    print()
    
    if uploader.failed:
        sys.exit(1)


if __name__ == "__main__":
    main()
