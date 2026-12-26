import os
from dataclasses import dataclass
from pathlib import Path

MULTIPART_OVERHEAD_BYTES = 64 * 1024


def _integer_from_env(name: str, default: int) -> int:
    raw = os.environ.get(name)
    if raw is None:
        return default
    try:
        return int(raw)
    except ValueError as exc:
        raise ValueError(f"{name} must be an integer") from exc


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
        return self.max_upload_bytes + MULTIPART_OVERHEAD_BYTES

    @classmethod
    def from_env(cls) -> "Settings":
        defaults = cls()
        storage = os.environ.get("STORAGE_DIR", str(defaults.storage_dir))
        if not storage.strip():
            raise ValueError("STORAGE_DIR must not be blank")
        return cls(
            storage_dir=Path(storage),
            log_level=os.environ.get("LOG_LEVEL", defaults.log_level).strip().upper(),
            max_upload_bytes=_integer_from_env("MAX_UPLOAD_BYTES", defaults.max_upload_bytes),
            upload_chunk_bytes=_integer_from_env("UPLOAD_CHUNK_BYTES", defaults.upload_chunk_bytes),
        )
