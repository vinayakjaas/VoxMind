"""
Chordy - Speaker Identification Service
Voice fingerprinting using SpeechBrain ECAPA-TDNN + FAISS.
Replaces heavy diarization with lightweight embedding clustering.
"""

import logging
import time
from typing import Optional
from uuid import UUID

import numpy as np
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score

from config import get_settings
from models.schemas import TranscriptSegment, SpeakerSegment
from services.audio_utils import AudioUtils
from services.embedding_service import EmbeddingStore

logger = logging.getLogger(__name__)
settings = get_settings()


class SpeakerIDService:
    """
    Speaker identification via embedding extraction + clustering.

    Pipeline:
    1. Split audio into chunks
    2. Extract 192-dim embedding per chunk (ECAPA-TDNN)
    3. Cluster embeddings (KMeans) → separate speakers
    4. Match cluster centroids against FAISS → identify known speakers
    """

    _instance: Optional["SpeakerIDService"] = None
    _model = None
    _classifier = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def _load_model(self):
        """Load SpeechBrain ECAPA-TDNN model."""
        if self._classifier is None:
            logger.info(f"Loading speaker embedding model: {settings.speaker_embedding_model}")
            start = time.time()

            from speechbrain.inference.speaker import EncoderClassifier

            self._classifier = EncoderClassifier.from_hparams(
                source=settings.speaker_embedding_model,
                savedir="./models_cache/spkrec-ecapa",
                run_opts={"device": "cpu"},
            )

            elapsed = time.time() - start
            logger.info(f"Speaker embedding model loaded in {elapsed:.1f}s")

        return self._classifier

    def extract_embedding(self, audio_data: np.ndarray, sample_rate: int = 16000) -> np.ndarray:
        """
        Extract a single speaker embedding from an audio segment.
        Returns a 192-dimensional numpy array.
        """
        import torch
        import torchaudio

        classifier = self._load_model()

        # Convert to torch tensor
        if isinstance(audio_data, np.ndarray):
            waveform = torch.tensor(audio_data, dtype=torch.float32).unsqueeze(0)
        else:
            waveform = audio_data

        # Resample if needed
        if sample_rate != 16000:
            resampler = torchaudio.transforms.Resample(sample_rate, 16000)
            waveform = resampler(waveform)

        # Extract embedding
        with torch.no_grad():
            embedding = classifier.encode_batch(waveform)
            embedding = embedding.squeeze().cpu().numpy()

        return embedding

    def extract_embeddings_from_chunks(
        self,
        audio_data: np.ndarray,
        sample_rate: int = 16000,
        chunk_duration: float = None,
    ) -> list[dict]:
        """
        Extract speaker embeddings from audio chunks.
        Returns list of dicts with 'embedding', 'start', 'end'.
        """
        chunk_dur = chunk_duration or settings.speaker_chunk_duration

        chunks = AudioUtils.chunk_audio(
            audio_data,
            sample_rate,
            chunk_duration=chunk_dur,
            overlap=0.5,
        )

        embeddings = []
        for i, chunk in enumerate(chunks):
            try:
                emb = self.extract_embedding(chunk["audio"], sample_rate)
                embeddings.append({
                    "embedding": emb,
                    "start": chunk["start"],
                    "end": chunk["end"],
                    "index": i,
                })
            except Exception as e:
                logger.warning(f"Failed to extract embedding for chunk {i}: {e}")
                continue

        logger.info(f"Extracted {len(embeddings)} embeddings from {len(chunks)} chunks")
        return embeddings

    def cluster_speakers(
        self,
        embeddings: list[dict],
        num_speakers: Optional[int] = None,
    ) -> dict[int, list[dict]]:
        """
        Cluster embeddings to identify distinct speakers.

        If num_speakers is None, automatically determines the optimal number
        using silhouette score.

        Returns a dict mapping cluster_id → list of embedding dicts.
        """
        if len(embeddings) < 2:
            return {0: embeddings}

        embedding_matrix = np.array([e["embedding"] for e in embeddings])

        if num_speakers is not None:
            n_clusters = min(num_speakers, len(embeddings))
        else:
            n_clusters = self._find_optimal_clusters(embedding_matrix)

        logger.info(f"Clustering {len(embeddings)} embeddings into {n_clusters} speakers")

        kmeans = KMeans(
            n_clusters=n_clusters,
            random_state=42,
            n_init=10,
            max_iter=300,
        )
        labels = kmeans.fit_predict(embedding_matrix)

        # Group embeddings by cluster
        clusters = {}
        for emb, label in zip(embeddings, labels):
            emb["cluster_id"] = int(label)
            if label not in clusters:
                clusters[label] = []
            clusters[label].append(emb)

        return clusters

    def _find_optimal_clusters(
        self,
        embedding_matrix: np.ndarray,
        max_speakers: int = None,
    ) -> int:
        """Find the optimal number of clusters using silhouette score."""
        max_k = min(max_speakers or settings.max_speakers, len(embedding_matrix) - 1)
        max_k = max(max_k, 2)

        if len(embedding_matrix) <= 2:
            return min(2, len(embedding_matrix))

        best_score = -1
        best_k = 2

        for k in range(2, max_k + 1):
            try:
                kmeans = KMeans(n_clusters=k, random_state=42, n_init=10)
                labels = kmeans.fit_predict(embedding_matrix)
                score = silhouette_score(embedding_matrix, labels)

                if score > best_score:
                    best_score = score
                    best_k = k
            except Exception:
                continue

        logger.info(f"Optimal clusters: {best_k} (silhouette score: {best_score:.3f})")
        return best_k

    def compute_cluster_centroids(
        self, clusters: dict[int, list[dict]]
    ) -> dict[int, np.ndarray]:
        """Compute the centroid embedding for each speaker cluster."""
        centroids = {}
        for cluster_id, embs in clusters.items():
            embeddings = np.array([e["embedding"] for e in embs])
            centroids[cluster_id] = np.mean(embeddings, axis=0)
        return centroids

    def identify_speakers(
        self,
        audio_data: np.ndarray,
        sample_rate: int,
        transcript_segments: list[TranscriptSegment],
        embedding_store: EmbeddingStore,
        num_speakers: Optional[int] = None,
    ) -> list[SpeakerSegment]:
        """
        Full speaker identification pipeline:
        1. Extract embeddings from audio chunks
        2. Cluster to separate speakers
        3. Match clusters against known speakers in FAISS
        4. Assign speaker labels to transcript segments

        Returns list of SpeakerSegment with speaker labels.
        """
        start_time = time.time()

        # Step 1: Extract embeddings
        chunk_embeddings = self.extract_embeddings_from_chunks(
            audio_data, sample_rate
        )

        if not chunk_embeddings:
            logger.warning("No embeddings extracted. Returning segments without speaker labels.")
            return [
                SpeakerSegment(
                    speaker_label="Speaker_1",
                    start=seg.start,
                    end=seg.end,
                    text=seg.text,
                    confidence=seg.confidence,
                )
                for seg in transcript_segments
            ]

        # Step 2: Cluster speakers
        clusters = self.cluster_speakers(chunk_embeddings, num_speakers)
        centroids = self.compute_cluster_centroids(clusters)

        # Step 3: Match against known speakers
        speaker_labels = {}
        for cluster_id, centroid in centroids.items():
            match = embedding_store.search(centroid, threshold=settings.speaker_similarity_threshold)
            if match:
                speaker_labels[cluster_id] = match["name"]
                logger.info(
                    f"Cluster {cluster_id} matched known speaker: {match['name']} "
                    f"(similarity: {match['similarity']:.3f})"
                )
            else:
                label = f"Speaker_{cluster_id + 1}"
                speaker_labels[cluster_id] = label
                # Store new speaker embedding
                embedding_store.add(centroid, label)
                logger.info(f"Cluster {cluster_id} → new speaker: {label}")

        # Step 4: Assign speaker labels to transcript segments
        speaker_segments = []
        for seg in transcript_segments:
            seg_mid = (seg.start + seg.end) / 2

            # Find the chunk embedding closest to this segment's midpoint
            closest_cluster = self._find_closest_cluster(
                seg_mid, chunk_embeddings, clusters
            )
            label = speaker_labels.get(closest_cluster, "Unknown")

            speaker_segments.append(
                SpeakerSegment(
                    speaker_label=label,
                    start=seg.start,
                    end=seg.end,
                    text=seg.text,
                    confidence=seg.confidence,
                )
            )

        elapsed = time.time() - start_time
        logger.info(
            f"Speaker identification complete: {len(centroids)} speakers, "
            f"{elapsed:.1f}s processing"
        )

        return speaker_segments

    @staticmethod
    def _find_closest_cluster(
        timestamp: float,
        chunk_embeddings: list[dict],
        clusters: dict[int, list[dict]],
    ) -> int:
        """Find which cluster the given timestamp belongs to."""
        best_cluster = 0
        best_distance = float("inf")

        for emb in chunk_embeddings:
            chunk_mid = (emb["start"] + emb["end"]) / 2
            distance = abs(timestamp - chunk_mid)
            if distance < best_distance:
                best_distance = distance
                best_cluster = emb.get("cluster_id", 0)

        return best_cluster

    @property
    def is_loaded(self) -> bool:
        return self._classifier is not None


# Singleton instance
speaker_id_service = SpeakerIDService()
