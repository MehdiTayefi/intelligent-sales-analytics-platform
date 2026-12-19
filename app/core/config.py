import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class Settings:
    storage_dir: Path = Path("storage")
    log_level: str = "INFO"
    max_upload_bytes: int = 256 * 1024 * 1024
    upload_chunk_bytes: int = 1024 * 1024

    def __post_init__(self) -> None:
        if self.log_level not in {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}:
            raise ValueError(f"Invalid LOG_LEVEL: {self.log_level}")
        if self.max_upload_bytes <= 0:
            raise ValueError("MAX_UPLOAD_BYTES must be positive")
        if self.upload_chunk_bytes <= 0:
            raise ValueError("UPLOAD_CHUNK_BYTES must be positive")

    @property
    def max_request_bytes(self) -> int:
        return self.max_upload_bytes + 64 * 1024

    @classmethod
    def from_env(cls) -> "Settings":
        storage_dir = Path(os.environ.get("STORAGE_DIR", "storage"))
        level = os.environ.get("LOG_LEVEL", "INFO").upper()
        return cls(
            storage_dir=storage_dir,
            log_level=level,
            max_upload_bytes=int(os.environ.get("MAX_UPLOAD_BYTES", str(256 * 1024 * 1024))),
            upload_chunk_bytes=int(os.environ.get("UPLOAD_CHUNK_BYTES", str(1024 * 1024))),
        )
