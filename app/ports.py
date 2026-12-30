from dataclasses import dataclass
from typing import BinaryIO, Protocol
from uuid import UUID

from app.schemas.dataset import DatasetRead, FileFormat


@dataclass(frozen=True, slots=True)
class StoredFile:
    key: str
    size: int
    sha256: str
    schema_version: int
    row_count: int


class DatasetStorage(Protocol):
    def save(self, dataset_id: UUID, file_format: FileFormat, source: BinaryIO) -> StoredFile: ...

    def delete(self, dataset_id: UUID, file_format: FileFormat) -> None: ...


class DatasetRepository(Protocol):
    def add(self, dataset: DatasetRead) -> None: ...

    def get(self, dataset_id: UUID) -> DatasetRead | None: ...

    def page(self, limit: int, offset: int) -> tuple[list[DatasetRead], int]: ...

    def remove(self, dataset_id: UUID) -> None: ...
