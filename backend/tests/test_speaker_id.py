"""
Chordy - Speaker ID Service Unit Tests
"""

import pytest
import numpy as np

from models.schemas import TranscriptSegment, SpeakerSegment


class TestSpeakerSegment:
    """Test speaker segment data models."""

    def test_speaker_segment_creation(self):
        seg = SpeakerSegment(
            speaker_label="Vinayak",
            start=0.0,
            end=3.5,
            text="Hello there",
            confidence=0.92,
        )
        assert seg.speaker_label == "Vinayak"
        assert seg.start == 0.0
        assert seg.end == 3.5

    def test_speaker_segment_default_values(self):
        seg = SpeakerSegment(
            speaker_label="Speaker_1",
            start=0.0,
            end=5.0,
            text="Test",
        )
        assert seg.speaker_id is None
        assert seg.confidence is None


class TestEmbeddingStore:
    """Test FAISS embedding store operations."""

    def setup_method(self):
        """Create a fresh embedding store for each test."""
        import tempfile
        import os

        self.temp_dir = tempfile.mkdtemp()
        from services.embedding_service import EmbeddingStore

        self.store = EmbeddingStore(
            index_path=os.path.join(self.temp_dir, "test.faiss"),
            metadata_path=os.path.join(self.temp_dir, "test.pkl"),
            embedding_dim=192,
        )

    def test_add_and_search(self):
        """Test adding an embedding and searching for it."""
        embedding = np.random.randn(192).astype(np.float32)
        self.store.add(embedding, "Test Speaker")

        assert self.store.get_speaker_count() == 1

        # Search for the same embedding should match
        result = self.store.search(embedding, threshold=0.5)
        assert result is not None
        assert result["name"] == "Test Speaker"

    def test_search_empty_store(self):
        """Test searching in an empty store returns None."""
        embedding = np.random.randn(192).astype(np.float32)
        result = self.store.search(embedding)
        assert result is None

    def test_multiple_speakers(self):
        """Test adding multiple speakers."""
        for i in range(5):
            emb = np.random.randn(192).astype(np.float32)
            self.store.add(emb, f"Speaker_{i}")

        assert self.store.get_speaker_count() == 5

    def test_get_all_speakers(self):
        """Test getting all speaker metadata."""
        emb1 = np.random.randn(192).astype(np.float32)
        emb2 = np.random.randn(192).astype(np.float32)
        self.store.add(emb1, "Alice")
        self.store.add(emb2, "Bob")

        all_speakers = self.store.get_all_speakers()
        assert len(all_speakers) == 2
        names = {s["name"] for s in all_speakers}
        assert "Alice" in names
        assert "Bob" in names

    def test_clear_store(self):
        """Test clearing all embeddings."""
        emb = np.random.randn(192).astype(np.float32)
        self.store.add(emb, "Test")
        assert self.store.get_speaker_count() == 1

        self.store.clear()
        assert self.store.get_speaker_count() == 0

    def test_search_top_k(self):
        """Test top-k search."""
        for i in range(5):
            emb = np.random.randn(192).astype(np.float32)
            self.store.add(emb, f"Speaker_{i}")

        query = np.random.randn(192).astype(np.float32)
        results = self.store.search_top_k(query, top_k=3)
        assert len(results) == 3


class TestSpeakerClustering:
    """Test speaker clustering logic."""

    def test_find_optimal_clusters(self):
        """Test automatic cluster count detection."""
        from services.speaker_id_service import SpeakerIDService

        service = SpeakerIDService()

        # Create clearly separable clusters
        np.random.seed(42)
        cluster1 = np.random.randn(10, 192) + 5
        cluster2 = np.random.randn(10, 192) - 5
        embedding_matrix = np.vstack([cluster1, cluster2]).astype(np.float32)

        n_clusters = service._find_optimal_clusters(embedding_matrix, max_speakers=5)
        assert 2 <= n_clusters <= 5

    def test_cluster_single_speaker(self):
        """Test clustering with only one chunk."""
        from services.speaker_id_service import SpeakerIDService

        service = SpeakerIDService()

        embeddings = [
            {"embedding": np.random.randn(192).astype(np.float32), "start": 0.0, "end": 5.0}
        ]
        clusters = service.cluster_speakers(embeddings)
        assert len(clusters) == 1
