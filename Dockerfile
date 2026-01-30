FROM python:3.11-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements first for better caching
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY app/ ./app/

# Create data directory for cookies and logs
RUN mkdir -p /app/data

# Environment variables
ENV HOST=0.0.0.0
ENV PORT=8000
ENV RELOAD=false
ENV COOKIE_KEY_PATH=/app/data/cookie.key
ENV COOKIE_DATA_PATH=/app/data/cookies.enc
ENV LOG_FILE=/app/data/app.log

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
