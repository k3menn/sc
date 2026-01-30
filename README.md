# SoundCloud Upload API

REST API service for uploading MP3 files to SoundCloud using cookie-based authentication.

## Features

- Cookie-based authentication (no OAuth required)
- MP3 file upload with metadata support (title, description, tags, privacy)
- Rate limiting to prevent account bans
- Secure cookie storage with encryption
- File validation (MP3 format, 500MB size limit)
- RESTful API interface with JSON responses
- Docker support

## Table of Contents

- [Installation](#installation)
- [Getting SoundCloud Cookies](#getting-soundcloud-cookies)
- [Running the Application](#running-the-application)
- [Docker](#docker)
- [API Usage](#api-usage)
- [API Endpoints](#api-endpoints)
- [Examples](#examples)
- [Testing](#testing)

## Installation

### Prerequisites

- Python 3.9 or higher
- A SoundCloud account

### Using pip

```bash
# Clone the repository
git clone <repository-url>
cd soundcloud-upload-api

# Install dependencies
pip install -r requirements.txt
```

### Using Docker

See the [Docker](#docker) section for detailed instructions.

## Getting SoundCloud Cookies

To use this API, you need to extract authentication cookies from your browser after logging into SoundCloud.

### Method 1: Using Browser Developer Tools (Chrome/Firefox)

1. Open your browser and go to [https://soundcloud.com](https://soundcloud.com)
2. Log in to your SoundCloud account
3. Open Developer Tools (F12 or Right-click → Inspect)
4. Go to the **Network** tab
5. Refresh the page and click on any request to `soundcloud.com`
6. Find the **Cookie** header in the Request Headers section
7. Copy the entire cookie string

Alternatively, in the **Application** tab (Chrome) or **Storage** tab (Firefox):
1. Expand **Cookies** and click on `https://soundcloud.com`
2. Copy all cookie values as a string in format: `name1=value1; name2=value2; ...`

### Cookie Format

The API expects a raw cookie string:

```json
{
  "cookies": "oauth_token=2-312569-123456789-AbCdEfGh; datadome=xyz123; sc_tracking_anonymous_id=%22uuid%22; ..."
}
```

**Required cookies:**
- `oauth_token` - Your authentication token (required)

**Important Notes:**
- Keep your cookies secure and never share them
- Cookies may expire after some time (typically 30-90 days)
- If uploads fail with authentication errors, refresh your cookies

## Running the Application

### Development Mode

```bash
# Using uvicorn directly
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

# Or using Python module
python -m uvicorn app.main:app --reload
```

### Production Mode

```bash
# With multiple workers for better performance
uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 4
```

The API will be available at `http://localhost:8000`

### Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `HOST` | Server host | `0.0.0.0` |
| `PORT` | Server port | `8000` |
| `COOKIE_KEY_PATH` | Path to encryption key | `data/cookie.key` |
| `COOKIE_DATA_PATH` | Path to encrypted cookies | `data/cookies.enc` |
| `LOG_FILE` | Log file path | `app.log` |
| `LOG_LEVEL` | Logging level | `INFO` |
| `RATE_LIMIT_MAX_UPLOADS` | Max uploads per window | `5` |
| `RATE_LIMIT_WINDOW_MINUTES` | Rate limit window | `10` |
| `MAX_FILE_SIZE_MB` | Maximum file size in MB | `500` |

## Docker

### Using Docker Compose (Recommended)

```bash
# Start the service
docker-compose up -d

# View logs
docker-compose logs -f

# Stop the service
docker-compose down
```

### Using Docker directly

```bash
# Build the image
docker build -t soundcloud-api .

# Run the container
docker run -d \
  -p 8000:8000 \
  -v ./data:/app/data \
  --name soundcloud-api \
  soundcloud-api
```

### Data Persistence

Cookie data is stored in the `./data` directory:
- `data/cookie.key` - Encryption key
- `data/cookies.enc` - Encrypted cookie data
- `data/app.log` - Application logs

## API Usage

### Interactive Documentation

Once the server is running, visit:
- **Swagger UI**: `http://localhost:8000/docs` - Interactive API testing

## API Endpoints

### 1. Configure Cookies

Store your SoundCloud authentication cookies.

**Endpoint:** `POST /api/auth/cookies`

**Request:**
```json
{
  "cookies": "oauth_token=2-312569-123456789-AbCdEfGh; datadome=xyz123; sc_tracking_anonymous_id=%22uuid%22"
}
```

**Response:**
```json
{
  "success": true,
  "message": "Cookies stored successfully"
}
```

### 2. Upload Track

Upload an MP3 file with optional metadata.

**Endpoint:** `POST /api/upload`

**Request:** `multipart/form-data`
- `file` (required): MP3 file (max 500MB)
- `title` (optional): Track title (defaults to filename)
- `description` (optional): Track description
- `tags` (optional): Comma-separated tags (e.g., "electronic,house,techno")
- `privacy` (optional): "public", "private", or "unlisted" (default: "public")

**Response:**
```json
{
  "success": true,
  "track_url": "https://soundcloud.com/username/track-title",
  "track_id": "123456789",
  "message": "Track uploaded successfully"
}
```

### 3. Health Check

Check if the service is running and authenticated.

**Endpoint:** `GET /api/health`

**Response:**
```json
{
  "status": "ok",
  "authenticated": true,
  "message": "Service is healthy"
}
```

## Examples

### Using cURL

#### 1. Store Cookies

```bash
curl -X POST http://localhost:8000/api/auth/cookies \
  -H "Content-Type: application/json" \
  -d '{
    "cookies": "oauth_token=2-312569-123456789-AbCdEfGh; datadome=xyz123; ..."
  }'
```

#### 2. Upload a Track (Basic)

```bash
curl -X POST http://localhost:8000/api/upload \
  -F "file=@/path/to/your/track.mp3"
```

#### 3. Upload a Track (With Metadata)

```bash
curl -X POST http://localhost:8000/api/upload \
  -F "file=@/path/to/your/track.mp3" \
  -F "title=My Awesome Track" \
  -F "description=This is a great track!" \
  -F "tags=electronic,house,techno" \
  -F "privacy=public"
```

#### 4. Check Health Status

```bash
curl http://localhost:8000/api/health
```

### Using Python Scripts

The `examples/` folder contains ready-to-use Python scripts:

#### Simple Upload
```bash
python examples/simple_upload.py track.mp3
```

#### Bulk Upload
```bash
# Upload all MP3s in a folder
python examples/bulk_upload.py /path/to/music/folder

# Upload specific files
python examples/bulk_upload.py track1.mp3 track2.mp3 track3.mp3
```

See [examples/README.md](examples/README.md) for detailed usage instructions.

### Using Python Requests

```python
import requests

# Base URL
BASE_URL = "http://localhost:8000"

# 1. Store cookies (copy full cookie string from browser)
cookies_data = {
    "cookies": "oauth_token=2-312569-123456789-AbCdEfGh; datadome=xyz123; ..."
}

response = requests.post(f"{BASE_URL}/api/auth/cookies", json=cookies_data)
print(response.json())

# 2. Upload a track
with open("track.mp3", "rb") as f:
    files = {"file": f}
    data = {
        "title": "My Track",
        "description": "A cool track",
        "tags": "electronic,house",
        "privacy": "public"
    }
    response = requests.post(f"{BASE_URL}/api/upload", files=files, data=data)
    print(response.json())

# 3. Check health
response = requests.get(f"{BASE_URL}/api/health")
print(response.json())
```

### Using HTTPie

```bash
# Store cookies
http POST localhost:8000/api/auth/cookies \
  cookies="oauth_token=2-312569-123456789-AbCdEfGh; datadome=xyz123; ..."

# Upload track
http -f POST localhost:8000/api/upload \
  file@track.mp3 \
  title="My Track" \
  description="A cool track" \
  tags="electronic,house" \
  privacy="public"

# Check health
http GET localhost:8000/api/health
```

## Error Handling

The API returns standardized error responses:

```json
{
  "success": false,
  "error": {
    "code": "ERROR_CODE",
    "message": "Human-readable error message",
    "details": {}
  }
}
```

### Common Error Codes

- **401 Unauthorized**: Invalid or missing cookies
  - Solution: Re-authenticate by posting fresh cookies

- **400 Bad Request**: Invalid file or metadata
  - File too large (>500MB)
  - Invalid MP3 format
  - Invalid privacy setting

- **429 Too Many Requests**: Rate limit exceeded
  - Solution: Wait before making more requests

- **502 Bad Gateway**: SoundCloud API error
  - Solution: Retry after a few moments

## Rate Limiting

The API implements rate limiting to protect your SoundCloud account:

- Default: 5 uploads per 10 minutes
- Requests exceeding the limit will be queued or rejected with HTTP 429
- Configure limits via environment variables

## Security

- Cookies are encrypted at rest using Fernet encryption
- Never commit your `.env` file or cookie files to version control
- Keep your `data/` directory secure
- Rotate cookies periodically for security

## Project Structure

```
.
├── app/
│   ├── __init__.py
│   ├── main.py              # FastAPI application entry point
│   ├── config.py            # Configuration management
│   ├── models/              # Pydantic models and data schemas
│   ├── services/            # Business logic (upload, validation, etc.)
│   └── api/                 # API endpoints and routers
├── data/                    # Cookie storage (gitignored)
├── tests/                   # Test suite
├── Dockerfile               # Docker image definition
├── docker-compose.yml       # Docker compose configuration
├── requirements.txt         # Python dependencies
└── README.md
```

## Testing

```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=app

# Run property-based tests only
pytest -k property

# Run unit tests only
pytest -k unit

# Run with verbose output
pytest -v
```

## Troubleshooting

### "Authentication failed" errors

- Your cookies may have expired - extract fresh cookies from your browser
- Ensure you copied the complete cookie string including `oauth_token`
- Check that you're logged into SoundCloud in your browser

### "Invalid MP3 format" errors

- Ensure your file is a valid MP3 (not just renamed)
- Try re-encoding the file with a tool like FFmpeg
- Check that the file isn't corrupted

### "Rate limit exceeded" errors

- Wait for the rate limit window to reset (default: 10 minutes)
- Reduce upload frequency
- Adjust rate limits in environment variables if needed

### Server won't start

- Check that port 8000 is not already in use
- Verify all dependencies are installed: `pip install -r requirements.txt`
- Check Python version: `python --version` (requires 3.9+)

### Docker issues

- Ensure the `data/` directory exists and is writable
- Check container logs: `docker-compose logs -f`
- Verify volume mounts are correct

## Disclaimer

This tool uses SoundCloud's internal web API, which is not officially supported. Use at your own risk. The authors are not responsible for any account issues that may arise from using this tool.

## Support

For issues and questions:
- Check the [Troubleshooting](#troubleshooting) section
- Review the API documentation at `/docs`
- Open an issue on GitHub
