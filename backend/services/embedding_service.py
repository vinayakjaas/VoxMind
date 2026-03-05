"""
Chordy - Embedding Store Service
FAISS-based vector database for speaker voice embeddings.
"""

import logging
import os
import pickle
from typing import Optional

import numpy as np

from config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


class EmbeddingStore:
    """
    Persistent vector store for speaker embeddings using FAISS.

    Stores:
    - FAISS index (.faiss file) for fast similarity search
    - Metadata (.pkl file) for speaker names and info
    """

    def __init__(
        self,
        index_path: Optional[str] = None,
        metadata_path: Optional[str] = None,
        embedding_dim: int = None,
    ):
        self.index_path = index_path or settings.faiss_index_path
        self.metadata_path = metadata_path or settings.faiss_metadata_path
        self.embedding_dim = embedding_dim or settings.faiss_embedding_dim

        self._index = None
        self._metadata: list[dict] = []

        # Load existing index if available
        self._load()

    def _ensure_index(self):
        """Create FAISS index if it doesn't exist."""
        if self._index is None:
            import faiss
            self._index = faiss.IndexFlatIP(self.embedding_dim)  # Inner Product (cosine sim with normalized vectors)
            logger.info(f"Created new FAISS index (dim={self.embedding_dim})")

    def _load(self):
        """Load FAISS index and metadata from disk."""
        import faiss

        if os.path.exists(self.index_path) and os.path.exists(self.metadata_path):
            try:
                self._index = faiss.read_index(self.index_path)
                with open(self.metadata_path, "rb") as f:
                    self._metadata = pickle.load(f)
                logger.info(
                    f"Loaded FAISS index: {self._index.ntotal} embeddings, "
                    f"{len(self._metadata)} metadata entries"
                )
            except Exception as e:
                logger.warning(f"Failed to load FAISS index: {e}. Starting fresh.")
                self._index = None
                self._metadata = []
        else:
            logger.info("No existing FAISS index found. Will create on first add.")

    def save(self):
        """Save FAISS index and metadata to disk."""
        if self._index is None:
            return

        import faiss

        # Ensure directory exists
        os.makedirs(os.path.dirname(self.index_path), exist_ok=True)

        faiss.write_index(self._index, self.index_path)
        with open(self.metadata_path, "wb") as f:
            pickle.dump(self._metadata, f)

        logger.info(f"Saved FAISS index: {self._index.ntotal} embeddings")

    def add(
        self,
        embedding: np.ndarray,
        name: str,
        metadata: Optional[dict] = None,
    ) -> int:
        """
        Add a speaker embedding to the store.
        Returns the index of the added embedding.
        """
        self._ensure_index()

        # Normalize embedding for cosine similarity
        normalized = self._normalize(embedding.reshape(1, -1).astype(np.float32))

        self._index.add(normalized)
        idx = self._index.ntotal - 1

        self._metadata.append({
            "index": idx,
            "name": name,
            "metadata": metadata or {},
        })

        # Auto-save
        self.save()

        logger.info(f"Added speaker embedding: {name} (index={idx})")
        return idx

    def search(
        self,
        embedding: np.ndarray,
        threshold: float = 0.75,
        top_k: int = 1,
    ) -> Optional[dict]:
        """
        Search for the closest matching speaker.
        Returns the best match if similarity >= threshold, else None.
        """
        if self._index is None or self._index.ntotal == 0:
            return None

        # Normalize query embedding
        query = self._normalize(embedding.reshape(1, -1).astype(np.float32))

        distances, indices = self._index.search(query, min(top_k, self._index.ntotal))

        if len(distances[0]) == 0:
            return None

        best_distance = float(distances[0][0])
        best_idx = int(indices[0][0])

        # Distance from IndexFlatIP is cosine similarity (for normalized vectors)
        similarity = best_distance

        if similarity >= threshold and best_idx < len(self._metadata):
            match = self._metadata[best_idx].copy()
            match["similarity"] = round(similarity, 4)
            logger.info(
                f"Speaker match found: {match['name']} "
                f"(similarity={similarity:.3f})"
            )
            return match

        return None

    def search_top_k(
        self,
        embedding: np.ndarray,
        top_k: int = 5,
    ) -> list[dict]:
        """Return top-k closest matches with similarities."""
        if self._index is None or self._index.ntotal == 0:
            return []

        query = self._normalize(embedding.reshape(1, -1).astype(np.float32))
        k = min(top_k, self._index.ntotal)

        distances, indices = self._index.search(query, k)

        results = []
        for dist, idx in zip(distances[0], indices[0]):
            idx = int(idx)
            if idx < len(self._metadata):
                entry = self._metadata[idx].copy()
                entry["similarity"] = round(float(dist), 4)
                results.append(entry)

        return results

    def update_embedding(
        self,
        idx: int,
        new_embedding: np.ndarray,
        alpha: float = 0.3,
    ):
        """
        Update a speaker's centroid using exponential moving average.
        new_centroid = alpha * new_embedding + (1 - alpha) * old_centroid
        """
        import faiss

        if self._index is None or idx >= self._index.ntotal:
            return

        # Reconstruct old embedding
        old_embedding = np.zeros(self.embedding_dim, dtype=np.float32)
        self._index.reconstruct(idx, old_embedding)

        # Compute updated centroid
        updated = alpha * new_embedding + (1 - alpha) * old_embedding
        updated = self._normalize(updated.reshape(1, -1).astype(np.float32))

        # FAISS doesn't support in-place update, so we need to rebuild
        # For small indices this is fine
        self._rebuild_with_update(idx, updated[0])
        self.save()

    def _rebuild_with_update(self, update_idx: int, new_vector: np.ndarray):
        """Rebuild index with an updated vector at the given index."""
        import faiss

        n = self._index.ntotal
        all_vectors = np.zeros((n, self.embedding_dim), dtype=np.float32)
        for i in range(n):
            self._index.reconstruct(i, all_vectors[i])

        all_vectors[update_idx] = new_vector

        self._index = faiss.IndexFlatIP(self.embedding_dim)
        self._index.add(all_vectors)

    def remove(self, idx: int):
        """Remove an embedding by index (rebuilds the index)."""
        import faiss

        if self._index is None or idx >= self._index.ntotal:
            return

        n = self._index.ntotal
        all_vectors = np.zeros((n, self.embedding_dim), dtype=np.float32)
        for i in range(n):
            self._index.reconstruct(i, all_vectors[i])

        # Remove the vector and metadata
        all_vectors = np.delete(all_vectors, idx, axis=0)
        self._metadata = [m for m in self._metadata if m["index"] != idx]

        # Re-index metadata
        for i, m in enumerate(self._metadata):
            m["index"] = i

        # Rebuild
        self._index = faiss.IndexFlatIP(self.embedding_dim)
        if len(all_vectors) > 0:
            self._index.add(all_vectors)

        self.save()

    def get_all_speakers(self) -> list[dict]:
        """Return all stored speaker metadata."""
        return [m.copy() for m in self._metadata]

    def get_speaker_count(self) -> int:
        """Return the number of stored speaker embeddings."""
        return self._index.ntotal if self._index else 0

    def clear(self):
        """Remove all embeddings and metadata."""
        import faiss

        self._index = faiss.IndexFlatIP(self.embedding_dim)
        self._metadata = []
        self.save()
        logger.info("Cleared all embeddings from store")

    @staticmethod
    def _normalize(vectors: np.ndarray) -> np.ndarray:
        """L2 normalize vectors for cosine similarity."""
        norms = np.linalg.norm(vectors, axis=1, keepdims=True)
        norms = np.where(norms == 0, 1, norms)
        return vectors / norms


# Singleton instance
embedding_store = EmbeddingStore()
