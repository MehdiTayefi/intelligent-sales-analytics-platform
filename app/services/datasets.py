import logging
import re
from datetime import UTC, datetime
from pathlib import PurePath
from threading import Lock
from typing import BinaryIO
from uuid import UUID, uuid4

from app.core.errors import DatasetNotFound, InvalidFilename, StorageError, UnsupportedFileType
from app.repositories.datasets import InMemoryDatasetRepository
from app.schemas.dataset import DatasetRead, FileFormat
from app.storage.local import LocalDatasetStorage

logger = logging.getLogger(__name__)

SAFE_FILENAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._ -]{0,127}\Z")
CONTENT_TYPES: dict[str, set[str]] = {
    "csv": {
        "text/csv", "application/csv", "text/plain", "application/vnd.ms-excel",
        "application/octet-stream",
    },
    "json": {"application/json", "text/json", "text/plain", "application/octet-stream"},
}


def validate_upload(filename: str | None, content_type: str | None) -> tuple[str, FileFormat, str]:
    if not filename or not SAFE_FILENAME.fullmatch(filename) or ".." in filename:
        raise InvalidFilename("Use a plain filename of 1–128 ASCII characters without path segments")
    if filename.endswith((" ", ".")):
        raise InvalidFilename("The filename must not end with a space or dot")
    extension = PurePath(filename).suffix.lower()
    file_format: FileFormat
    if extension == ".csv":
        file_format = "csv"
    elif extension == ".json":
        file_format = "json"
    else:
        raise UnsupportedFileType("Only .csv and .json files are supported")
    media_type = (content_type or "application/octet-stream").split(";", 1)[0].strip().lower()
    if media_type not in CONTENT_TYPES[file_format]:
        raise UnsupportedFileType("The content type does not match the file extension")
    return filename, file_format, media_type


class DatasetService:
    def __init__(
        self,
        repository: InMemoryDatasetRepository,
        storage: LocalDatasetStorage
    ) -> None:
        self.repository = repository
        self.storage = storage
        self._delete_lock = Lock()

    def create(
        self,
        filename: str | None,
        content_type: str | None,
        source: BinaryIO
    ) -> DatasetRead:
        name, file_format, media_type = validate_upload(filename, content_type)
        dataset_id = uuid4()
        try:
            stored = self.storage.save(dataset_id, file_format, source)
        except OSError as exc:
            logger.exception("Could not save dataset %s", dataset_id)
            raise StorageError("Could not save dataset") from exc

        try:
            dataset = DatasetRead(
                id=dataset_id,
                filename=name,
                file_format=file_format,
                content_type=media_type,
                storage_key=stored.key,
                file_size=stored.size,
                sha256=stored.sha256,
                created_at=datetime.now(UTC),
            )
            self.repository.add(dataset)
        except Exception as exc:
            try:
                self.storage.delete(dataset_id, file_format)
            except OSError:
                logger.exception("Could not roll back file for dataset %s", dataset_id)
            logger.exception("Could not register dataset %s", dataset_id)
            raise StorageError("Could not register dataset") from exc

        logger.info("Dataset %s registered (%s bytes)", dataset_id, dataset.file_size)
        return dataset

    def get(self, dataset_id: UUID) -> DatasetRead:
        dataset = self.repository.get(dataset_id)
        if dataset is None:
            raise DatasetNotFound("Dataset not found")
        return dataset

    def list(self) -> list[DatasetRead]:
        return self.repository.list()

    def delete(self, dataset_id: UUID) -> None:
        with self._delete_lock:
            dataset = self.get(dataset_id)
            try:
                self.storage.delete(dataset_id, dataset.file_format)
            except OSError as exc:
                logger.exception("Could not delete dataset %s", dataset_id)
                raise StorageError("Could not delete dataset") from exc
            self.repository.remove(dataset_id)
