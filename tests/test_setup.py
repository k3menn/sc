"""
Basic setup verification tests
"""

import pytest
from fastapi.testclient import TestClient
from app.main import app


def test_app_imports():
    """Verify the FastAPI app can be imported"""
    assert app is not None
    assert app.title == "SoundCloud Upload API"


def test_root_endpoint():
    """Test the root endpoint returns expected data"""
    client = TestClient(app)
    response = client.get("/")
    
    assert response.status_code == 200
    data = response.json()
    assert data["name"] == "SoundCloud Upload API"
    assert data["version"] == "0.1.0"
    assert data["status"] == "running"


def test_health_endpoint():
    """Test the health check endpoint (Requirement 6.3)"""
    client = TestClient(app)
    response = client.get("/api/health")
    
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert "authenticated" in data
    assert "message" in data
