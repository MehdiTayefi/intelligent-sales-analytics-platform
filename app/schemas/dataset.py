from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict

FileFormat = Literal["csv", "json"]


class DatasetRead(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: UUID
    filename: str
    file_format: FileFormat
    content_type: str
    storage_key: str
    file_size: int
    sha256: str
    created_at: datetime
