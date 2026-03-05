"""
Chordy - RAG (Retrieval-Augmented Generation) Service
Indexes conversation transcripts into a FAISS vector store for chatbot Q&A.

Uses sentence-transformers for text embeddings (different from speaker voice embeddings).
"""

import logging
import os
import pickle
from typing import Optional

import numpy as np

from config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()

# Text embedding dimension for all-MiniLM-L6-v2
TEXT_EMBEDDING_DIM = 384


class RAGService:
    """
    RAG service for conversation transcript Q&A.

    Indexes transcript segments as text embeddings in a FAISS index,
    then retrieves the most relevant chunks when a user asks a question.
    """

    _instance: Optional["RAGService"] = None
    _model = None
    _index = None
    _chunks: list[dict] = []

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._chunks = []
            cls._instance._index = None
            cls._instance._model = None
        return cls._instance

    def _get_model(self):
        """Lazy-load the sentence-transformer model."""
        if self._model is None:
            try:
                from sentence_transformers import SentenceTransformer

                model_name = "all-MiniLM-L6-v2"
                cache_dir = os.path.join(
                    os.path.dirname(__file__), "..", "models_cache"
                )
                os.makedirs(cache_dir, exist_ok=True)

                logger.info(f"Loading text embedding model: {model_name}")
                self._model = SentenceTransformer(model_name, cache_folder=cache_dir)
                logger.info("Text embedding model loaded successfully")
            except Exception as e:
                logger.error(f"Failed to load text embedding model: {e}")
                raise
        return self._model

    def _ensure_index(self):
        """Create FAISS index if it doesn't exist."""
        if self._index is None:
            try:
                import faiss

                self._index = faiss.IndexFlatIP(TEXT_EMBEDDING_DIM)  # Inner Product (cosine after normalization)
                logger.info("Created new FAISS text index")
            except Exception as e:
                logger.error(f"Failed to create FAISS index: {e}")
                raise

    def _normalize(self, vectors: np.ndarray) -> np.ndarray:
        """L2 normalize vectors for cosine similarity."""
        norms = np.linalg.norm(vectors, axis=1, keepdims=True)
        norms = np.where(norms == 0, 1, norms)
        return vectors / norms

    def embed_text(self, texts: list[str]) -> np.ndarray:
        """Generate embeddings for a list of texts."""
        model = self._get_model()
        embeddings = model.encode(texts, show_progress_bar=False, convert_to_numpy=True)
        return self._normalize(embeddings.astype(np.float32))

    def index_conversation(
        self,
        conversation_id: str,
        segments: list[dict],
        conversation_title: str = "",
    ):
        """
        Index a conversation's transcript segments into the FAISS store.

        Each segment is stored as a chunk with its metadata for retrieval.
        Adjacent segments from the same speaker are merged into larger chunks
        for better context.
        """
        self._ensure_index()

        # Remove existing chunks for this conversation (re-index support)
        self._remove_conversation(conversation_id)

        if not segments:
            logger.warning(f"No segments to index for conversation {conversation_id}")
            return

        # Build chunks from segments - merge adjacent same-speaker segments
        chunks = self._build_chunks(conversation_id, segments, conversation_title)

        if not chunks:
            return

        # Generate embeddings
        texts = [c["text"] for c in chunks]
        embeddings = self.embed_text(texts)

        # Add to FAISS index
        self._index.add(embeddings)
        self._chunks.extend(chunks)

        logger.info(
            f"Indexed {len(chunks)} chunks for conversation {conversation_id} "
            f"(total: {len(self._chunks)} chunks in store)"
        )

    def _build_chunks(
        self,
        conversation_id: str,
        segments: list[dict],
        conversation_title: str,
    ) -> list[dict]:
        """
        Build indexable chunks from transcript segments.
        Merges adjacent same-speaker segments and creates overlapping context windows.
        """
        chunks = []

        # Sort segments by start time
        sorted_segs = sorted(segments, key=lambda s: s.get("start_time", s.get("start", 0)))

        # Merge adjacent same-speaker segments
        merged = []
        current = None

        for seg in sorted_segs:
            speaker = seg.get("speaker_label", seg.get("speaker", "Unknown"))
            text = seg.get("text", "")
            start = seg.get("start_time", seg.get("start", 0))
            end = seg.get("end_time", seg.get("end", 0))

            if current and current["speaker"] == speaker:
                # Merge with current
                current["text"] += " " + text
                current["end"] = end
            else:
                if current:
                    merged.append(current)
                current = {
                    "speaker": speaker,
                    "text": text,
                    "start": start,
                    "end": end,
                }

        if current:
            merged.append(current)

        # Create chunks with context (sliding window of ~3 merged segments)
        window_size = 3
        for i in range(len(merged)):
            # Get window of segments for context
            window_start = max(0, i - 1)
            window_end = min(len(merged), i + window_size)
            window = merged[window_start:window_end]

            # Build chunk text without speaker labels — just the plain text
            chunk_lines = []
            for seg in window:
                chunk_lines.append(seg['text'])
            chunk_text = " ".join(chunk_lines)

            # Primary segment is the current one
            primary = merged[i]

            chunks.append({
                "conversation_id": conversation_id,
                "conversation_title": conversation_title,
                "speaker": primary["speaker"],
                "text": chunk_text,
                "start_time": window[0]["start"],
                "end_time": window[-1]["end"],
                "primary_text": primary["text"],
            })

        return chunks

    def _remove_conversation(self, conversation_id: str):
        """Remove all chunks for a conversation and rebuild the index."""
        if not self._chunks:
            return

        # Filter out chunks for this conversation
        remaining = [c for c in self._chunks if c["conversation_id"] != conversation_id]

        if len(remaining) == len(self._chunks):
            return  # Nothing to remove

        # Rebuild index
        self._chunks = remaining
        self._rebuild_index()

        logger.info(f"Removed conversation {conversation_id} from RAG index")

    def _rebuild_index(self):
        """Rebuild the entire FAISS index from current chunks."""
        import faiss

        self._index = faiss.IndexFlatIP(TEXT_EMBEDDING_DIM)

        if self._chunks:
            texts = [c["text"] for c in self._chunks]
            embeddings = self.embed_text(texts)
            self._index.add(embeddings)

    def search(
        self,
        query: str,
        top_k: int = 5,
        conversation_id: Optional[str] = None,
    ) -> list[dict]:
        """
        Search for relevant transcript chunks given a user query.

        Returns the top-k most relevant chunks with similarity scores.
        Optionally filter by conversation_id.
        """
        if not self._chunks or self._index is None:
            return []

        # Embed the query
        query_embedding = self.embed_text([query])

        # Search with extra results to account for filtering
        search_k = min(top_k * 3 if conversation_id else top_k, len(self._chunks))
        similarities, indices = self._index.search(query_embedding, search_k)

        results = []
        for sim, idx in zip(similarities[0], indices[0]):
            if idx < 0 or idx >= len(self._chunks):
                continue

            chunk = self._chunks[idx]

            # Filter by conversation_id if specified
            if conversation_id and chunk["conversation_id"] != conversation_id:
                continue

            results.append({
                "conversation_id": chunk["conversation_id"],
                "conversation_title": chunk["conversation_title"],
                "speaker": chunk["speaker"],
                "text": chunk["primary_text"],
                "context": chunk["text"],
                "start_time": chunk["start_time"],
                "end_time": chunk["end_time"],
                "similarity": float(sim),
            })

            if len(results) >= top_k:
                break

        return results

    def build_rag_context(
        self,
        query: str,
        top_k: int = 5,
        conversation_id: Optional[str] = None,
    ) -> str:
        """
        Build a context string from retrieved chunks for the LLM.
        """
        results = self.search(query, top_k, conversation_id)

        if not results:
            return "No relevant conversation transcripts found."

        context_parts = []
        for i, r in enumerate(results, 1):
            title = r["conversation_title"] or r["conversation_id"][:8]
            time_range = f"{r['start_time']:.1f}s - {r['end_time']:.1f}s"
            context_parts.append(
                f"--- Source {i} (Conversation: \"{title}\", Time: {time_range}) ---\n"
                f"{r['context']}\n"
            )

        return "\n".join(context_parts)

    def index_all_conversations(self, conversations: list[dict]):
        """
        Bulk index multiple conversations.
        Each conversation dict should have: id, title, segments.
        """
        total_chunks = 0
        for conv in conversations:
            self.index_conversation(
                conversation_id=conv["id"],
                segments=conv["segments"],
                conversation_title=conv.get("title", ""),
            )
            total_chunks += len([c for c in self._chunks if c["conversation_id"] == conv["id"]])

        logger.info(f"Bulk indexed {len(conversations)} conversations ({total_chunks} total chunks)")

    @property
    def total_chunks(self) -> int:
        """Return total number of indexed chunks."""
        return len(self._chunks)

    @property
    def indexed_conversations(self) -> list[str]:
        """Return list of indexed conversation IDs."""
        return list(set(c["conversation_id"] for c in self._chunks))

    def clear(self):
        """Clear all indexed data."""
        import faiss

        self._index = faiss.IndexFlatIP(TEXT_EMBEDDING_DIM)
        self._chunks = []
        logger.info("RAG index cleared")


# Singleton instance
rag_service = RAGService()
