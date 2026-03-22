"""
Embeddings Engine + FAISS Vector Database
Encodes text into vectors using Sentence Transformers and stores them
in a FAISS index for fast similarity search.

✅ Zero API cost — runs entirely locally.
"""

import numpy as np
from pathlib import Path
from typing import Any
from loguru import logger

try:
    from sentence_transformers import SentenceTransformer
    import faiss
except ImportError as e:
    logger.warning(f"Embeddings library not installed: {e}")

from config.settings import settings


class EmbeddingsEngine:
    """
    Text embedding + vector storage engine.
    Uses Sentence Transformers (all-MiniLM-L6-v2) for encoding
    and FAISS for fast nearest-neighbor search.
    """

    MODEL_NAME = "all-MiniLM-L6-v2"
    DIMENSION = 384  # Output dimension for MiniLM
    INDEX_FILE = "job_index.faiss"
    METADATA_FILE = "job_metadata.npy"

    def __init__(self, model_name: str | None = None):
        """
        Initialize the embedding model and FAISS index.

        Args:
            model_name: Override default model (optional)
        """
        self.model_name = model_name or self.MODEL_NAME
        self._model = None
        self._index = None
        self._metadata: list[dict] = []  # Store job_id + other info per vector
        self._index_path = settings.data_dir / self.INDEX_FILE
        self._meta_path = settings.data_dir / self.METADATA_FILE

        # Try to load existing index
        self._load_index()

    @property
    def model(self) -> "SentenceTransformer":
        """Lazy load the model (saves ~2s on startup if not needed)."""
        if self._model is None:
            logger.info(f"⏳ Loading embedding model: {self.model_name}...")
            self._model = SentenceTransformer(self.model_name)
            logger.info(f"✅ Embedding model loaded: {self.model_name}")
        return self._model

    @property
    def index(self) -> "faiss.IndexFlatIP":
        """Get or create the FAISS index."""
        if self._index is None:
            # Use Inner Product (cosine similarity with normalized vectors)
            self._index = faiss.IndexFlatIP(self.DIMENSION)
            logger.info(f"✅ FAISS index created (dim={self.DIMENSION})")
        return self._index

    # ─── Core Encoding ────────────────────────────────

    def encode(self, text: str | list[str], normalize: bool = True) -> np.ndarray:
        """
        Encode text into vector embedding(s).

        Args:
            text: Single string or list of strings
            normalize: If True, L2 normalize for cosine similarity

        Returns:
            numpy array of shape (n, 384)
        """
        if isinstance(text, str):
            text = [text]

        embeddings = self.model.encode(
            text,
            show_progress_bar=False,
            convert_to_numpy=True,
            normalize_embeddings=normalize,
        )

        return embeddings

    def encode_single(self, text: str) -> np.ndarray:
        """Encode a single text, return 1D vector."""
        return self.encode(text)[0]

    # ─── FAISS Index Operations ───────────────────────

    def add_to_index(self, texts: list[str], metadata: list[dict]) -> int:
        """
        Add text embeddings to the FAISS index with metadata.

        Args:
            texts: List of text strings to encode and store
            metadata: List of dicts with info per vector (e.g., {"job_id": 1})

        Returns:
            Number of vectors added
        """
        if len(texts) != len(metadata):
            raise ValueError("texts and metadata must have same length")

        if not texts:
            return 0

        embeddings = self.encode(texts)
        self.index.add(embeddings.astype(np.float32))
        self._metadata.extend(metadata)

        logger.info(f"📥 Added {len(texts)} vectors to index (total: {self.index.ntotal})")
        return len(texts)

    def search(
        self,
        query: str,
        k: int = 10,
        min_score: float = 0.0,
    ) -> list[dict[str, Any]]:
        """
        Search for most similar items in the index.

        Args:
            query: Search query text
            k: Number of results to return
            min_score: Minimum similarity score (0-1)

        Returns:
            List of dicts: [{metadata, score, rank}, ...]
        """
        if self.index.ntotal == 0:
            logger.warning("⚠️ Index is empty, nothing to search")
            return []

        query_vec = self.encode(query).astype(np.float32)
        k = min(k, self.index.ntotal)

        scores, indices = self.index.search(query_vec, k)

        results = []
        for rank, (score, idx) in enumerate(zip(scores[0], indices[0])):
            if idx < 0 or score < min_score:
                continue

            result = {
                "rank": rank + 1,
                "score": float(score),
                "index": int(idx),
            }

            # Attach metadata if available
            if idx < len(self._metadata):
                result.update(self._metadata[idx])

            results.append(result)

        return results

    def find_similar_jobs(self, job_text: str, k: int = 10) -> list[dict]:
        """Convenience: find jobs most similar to a given text."""
        return self.search(job_text, k=k, min_score=0.3)

    # ─── Persistence ─────────────────────────────────

    def save_index(self):
        """Save FAISS index and metadata to disk."""
        if self._index is not None and self.index.ntotal > 0:
            faiss.write_index(self.index, str(self._index_path))
            np.save(str(self._meta_path), self._metadata, allow_pickle=True)
            logger.info(
                f"💾 Index saved: {self.index.ntotal} vectors → {self._index_path}"
            )

    def _load_index(self):
        """Load existing FAISS index from disk if available."""
        if self._index_path.exists() and self._meta_path.exists():
            try:
                self._index = faiss.read_index(str(self._index_path))
                self._metadata = np.load(
                    str(self._meta_path), allow_pickle=True
                ).tolist()
                logger.info(
                    f"📂 Index loaded: {self._index.ntotal} vectors from disk"
                )
            except Exception as e:
                logger.warning(f"⚠️ Could not load index: {e}")
                self._index = None
                self._metadata = []

    def clear_index(self):
        """Reset the index (clear all vectors)."""
        self._index = faiss.IndexFlatIP(self.DIMENSION)
        self._metadata = []
        # Remove files
        if self._index_path.exists():
            self._index_path.unlink()
        if self._meta_path.exists():
            self._meta_path.unlink()
        logger.info("🗑️ Index cleared")

    # ─── Utilities ────────────────────────────────────

    @property
    def total_vectors(self) -> int:
        """Number of vectors in the index."""
        return self.index.ntotal if self._index else 0

    def compute_similarity(self, text1: str, text2: str) -> float:
        """Compute cosine similarity between two texts."""
        vec1 = self.encode_single(text1)
        vec2 = self.encode_single(text2)
        return float(np.dot(vec1, vec2))

    def __repr__(self):
        return (
            f"EmbeddingsEngine(model='{self.model_name}', "
            f"vectors={self.total_vectors})"
        )


# ─── Module-level singleton ──────────────────────────
_engine = None


def get_engine() -> EmbeddingsEngine:
    """Get or create the embeddings engine (lazy singleton)."""
    global _engine
    if _engine is None:
        _engine = EmbeddingsEngine()
    return _engine
