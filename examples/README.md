# SoundCloud Upload API - Examples

This folder contains example scripts demonstrating how to use the SoundCloud Upload API.

## Prerequisites

Before running these examples:

1. Start the API server:
   ```bash
   uvicorn app.main:app --reload
   ```

2. Obtain your SoundCloud cookies (see main README.md)

3. Update the `COOKIES` string in each script with your actual cookies

## Examples

### 1. Simple Upload (`simple_upload.py`)

Upload a single MP3 file with metadata.

**Usage:**
```bash
python simple_upload.py /path/to/track.mp3
```

**Features:**
- Stores authentication cookies
- Checks API health
- Uploads a single track
- Displays upload progress and results

**Example:**
```bash
python simple_upload.py "my_awesome_track.mp3"
```

### 2. Bulk Upload (`bulk_upload.py`)

Upload multiple MP3 files with automatic rate limiting and error handling.

**Usage:**
```bash
# Upload all MP3 files in a folder
python bulk_upload.py /path/to/music/folder

# Upload specific files
python bulk_upload.py track1.mp3 track2.mp3 track3.mp3
```

**Features:**
- Batch upload multiple files
- Automatic rate limiting with delays
- Retry logic for failed uploads
- Progress tracking
- Upload summary report

**Example:**
```bash
# Upload all tracks in a folder
python bulk_upload.py ./my_music

# Upload specific tracks
python bulk_upload.py "track1.mp3" "track2.mp3" "track3.mp3"
```

## Configuration

Both scripts have configurable settings at the top:

```python
# API endpoint
API_BASE_URL = "http://localhost:8000"

# Your cookies (REPLACE THIS!)
# Copy the full cookie string from browser Developer Tools:
# 1. Go to Network tab
# 2. Click any request to soundcloud.com
# 3. Find "Cookie" header and copy the value
COOKIES = "oauth_token=your-token-here; datadome=xyz123; sc_tracking_anonymous_id=%22uuid%22; ..."

# Upload settings (bulk_upload.py only)
DEFAULT_PRIVACY = "public"  # "public", "private", or "unlisted"
DEFAULT_TAGS = "api,automated,bulk-upload"
RETRY_DELAY = 60  # seconds to wait on rate limit
MAX_RETRIES = 3
```

## Customizing Uploads

### Adding Custom Metadata

Modify the upload calls to include custom metadata:

```python
result = upload_track(
    file_path="track.mp3",
    title="My Custom Title",
    description="This is my track description",
    tags="electronic,house,techno",
    privacy="public"
)
```

### Changing Privacy Settings

Set the privacy level for your uploads:
- `"public"` - Visible to everyone
- `"private"` - Only visible to you
- `"unlisted"` - Accessible via link only

### Adjusting Rate Limits

In `bulk_upload.py`, adjust the delay between uploads:

```python
uploader.upload_batch(all_files, delay_between=10)  # 10 seconds between uploads
```

## Error Handling

Both scripts include error handling for common issues:

- **Authentication errors**: Check your cookies
- **Rate limiting**: Automatic retry with delays
- **File validation errors**: Invalid MP3 or file too large
- **Network errors**: Connection timeouts and retries

## Tips

1. **Test with one file first**: Use `simple_upload.py` to verify your setup
2. **Start small**: Test bulk uploads with a few files before uploading many
3. **Monitor rate limits**: The API enforces rate limits to protect your account
4. **Check file sizes**: Files must be under 500MB
5. **Use valid MP3s**: Ensure files are properly encoded MP3 format

## Troubleshooting

### "Connection refused" error
- Make sure the API server is running: `uvicorn app.main:app --reload`
- Check that you're using the correct port (default: 8000)

### "Authentication failed" error
- Update the `COOKIES` string with a fresh cookie string from your browser
- Ensure the string contains `oauth_token`

### "Rate limit exceeded" error
- Increase the `delay_between` parameter in bulk uploads
- Wait for the rate limit window to reset (default: 10 minutes)

### "Invalid MP3 format" error
- Verify the file is a valid MP3 (not just renamed)
- Try re-encoding with FFmpeg: `ffmpeg -i input.mp3 -codec:a libmp3lame output.mp3`

## Advanced Usage

### Using as a Library

You can import and use the uploader classes in your own scripts:

```python
from bulk_upload import BulkUploader

uploader = BulkUploader(base_url="http://localhost:8000")
uploader.store_cookies("oauth_token=...; datadome=...; ...")
uploader.upload_batch(my_files, delay_between=5)
uploader.print_summary()
```

### Integration with Other Tools

These scripts can be integrated with:
- Music production workflows
- Automated release pipelines
- Content management systems
- Backup and archival tools

## Support

For issues with these examples:
1. Check the main README.md for setup instructions
2. Verify the API server is running and accessible
3. Review the API documentation at `http://localhost:8000/docs`
4. Check the server logs for detailed error messages
