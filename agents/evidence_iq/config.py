"""Runtime settings, bounded to keep the in-memory service lightweight."""
import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    chunk_size: int = int(os.getenv("EVIDENCE_CHUNK_SIZE", "1200"))
    overlap: int = int(os.getenv("EVIDENCE_CHUNK_OVERLAP", "150"))
    top_k: int = int(os.getenv("EVIDENCE_TOP_K", "6"))
    max_bytes: int = int(os.getenv("EVIDENCE_MAX_BYTES", "10485760"))
    model: str = os.getenv("EVIDENCE_MODEL", "gemini-4-hydrogen")
    embedding_model: str = os.getenv("EVIDENCE_EMBEDDING_MODEL", "gemini-embedding-001")

    def __post_init__(self):
        if not 0 <= self.overlap < self.chunk_size or min(self.top_k, self.max_bytes) < 1:
            raise ValueError("Invalid EvidenceIQ size or retrieval settings")


settings = Settings()
