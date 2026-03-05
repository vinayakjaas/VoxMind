"""
Chordy - API Integration Tests
Tests for the REST API endpoints.
"""

import os
import pytest
from unittest.mock import patch, MagicMock
from fastapi.testclient import TestClient


# Skip if dependencies not installed
pytest.importorskip("fastapi")


class TestHealthEndpoints:
    """Test health check endpoints."""

    def setup_method(self):
        """Set up test client."""
        # Set test environment
        os.environ["APP_ENV"] = "testing"
        os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///./test.db"

        from main import app
        self.client = TestClient(app)

    def test_root_endpoint(self):
        """Test root endpoint returns basic info."""
        response = self.client.get("/")
        assert response.status_code == 200
        data = response.json()
        assert data["name"] == "Chordy"
        assert data["version"] == "0.1.0"
        assert "docs" in data

    def test_health_endpoint(self):
        """Test health endpoint returns service status."""
        response = self.client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert "status" in data
        assert "services" in data
        assert "api" in data["services"]


class TestAudioUpload:
    """Test audio upload endpoints."""

    def setup_method(self):
        os.environ["APP_ENV"] = "testing"
        from main import app
        self.client = TestClient(app)

    def test_upload_invalid_format(self):
        """Test uploading an unsupported file format."""
        # Create a fake text file
        response = self.client.post(
            "/api/conversations/upload",
            files={"audio": ("test.txt", b"not audio", "text/plain")},
        )
        assert response.status_code == 400

    def test_upload_missing_file(self):
        """Test uploading without a file."""
        response = self.client.post("/api/conversations/upload")
        assert response.status_code == 422  # Validation error


class TestConversations:
    """Test conversation CRUD endpoints."""

    def setup_method(self):
        os.environ["APP_ENV"] = "testing"
        from main import app
        self.client = TestClient(app)

    def test_list_conversations(self):
        """Test listing conversations."""
        response = self.client.get("/api/conversations")
        assert response.status_code == 200
        data = response.json()
        assert "conversations" in data
        assert "total" in data

    def test_get_nonexistent_conversation(self):
        """Test getting a conversation that doesn't exist."""
        import uuid
        fake_id = str(uuid.uuid4())
        response = self.client.get(f"/api/conversations/{fake_id}")
        assert response.status_code == 404


class TestSpeakers:
    """Test speaker management endpoints."""

    def setup_method(self):
        os.environ["APP_ENV"] = "testing"
        from main import app
        self.client = TestClient(app)

    def test_list_speakers(self):
        """Test listing speakers."""
        response = self.client.get("/api/speakers")
        assert response.status_code == 200

    def test_list_embedding_speakers(self):
        """Test listing speakers from FAISS."""
        response = self.client.get("/api/speakers/embeddings")
        assert response.status_code == 200
        data = response.json()
        assert "total" in data
        assert "speakers" in data


class TestAnalysis:
    """Test analysis endpoints."""

    def setup_method(self):
        os.environ["APP_ENV"] = "testing"
        from main import app
        self.client = TestClient(app)

    def test_get_analysis_not_found(self):
        """Test getting analysis for non-existent conversation."""
        import uuid
        fake_id = str(uuid.uuid4())
        response = self.client.get(f"/api/conversations/{fake_id}/analysis")
        assert response.status_code == 404
