from threading import RLock
from uuid import UUID

from app.schemas.dataset import DatasetRead


class InMemoryDatasetRepository:
    def __init__(self) -> None:
        self._datasets: dict[UUID, DatasetRead] = {}
        self._lock = RLock()

    def add(self, dataset: DatasetRead) -> None:
        with self._lock:
            if dataset.id in self._datasets:
                raise ValueError("Dataset ID already exists")
            self._datasets[dataset.id] = dataset

    def get(self, dataset_id: UUID) -> DatasetRead | None:
        with self._lock:
            return self._datasets.get(dataset_id)

    def list(self) -> list[DatasetRead]:
        with self._lock:
            return sorted(
                self._datasets.values(),
                key=lambda dataset: (dataset.created_at, dataset.id),
                reverse=True,
            )

    def remove(self, dataset_id: UUID) -> None:
        with self._lock:
            self._datasets.pop(dataset_id, None)
