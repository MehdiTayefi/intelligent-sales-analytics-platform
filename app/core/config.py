import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class Settings:
    storage_dir: Path = Path("storage")
    log_level: str = "INFO"

    @classmethod
    def from_env(cls) -> "Settings":
        storage_dir = Path(os.environ.get("STORAGE_DIR", "storage"))
        level = os.environ.get("LOG_LEVEL", "INFO").upper()
        if level not in {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}:
            raise ValueError(f"Invalid LOG_LEVEL: {level}")
        return cls(storage_dir=storage_dir, log_level=level)