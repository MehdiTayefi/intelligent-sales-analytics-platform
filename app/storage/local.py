import codecs
import hashlib
import tempfile
from pathlib import Path
from typing import BinaryIO
from uuid import UUID

from app.core.errors import EmptyFile, FileTooLarge, InvalidFileContent
from app.ports import StoredFile
from app.schemas.dataset import FileFormat
from app.validation import validate_dataset


class LocalDatasetStorage:
    def __init__(self, root: Path, max_bytes: int, chunk_bytes: int) -> None:
        self.root = Path(root)
        self.max_bytes = max_bytes
        self.chunk_bytes = chunk_bytes

    def save(self, dataset_id: UUID, file_format: FileFormat, source: BinaryIO) -> StoredFile:
        target_dir = self.root / "uploads"
        target_dir.mkdir(parents=True, exist_ok=True)
        target = target_dir / f"{dataset_id}.{file_format}"
        checksum = hashlib.sha256()
        decoder = codecs.getincrementaldecoder("utf-8-sig")(errors="strict")
        size = 0
        temporary_path: Path | None = None

        def inspect_text(data: bytes, *, final: bool = False) -> None:
            try:
                decoded = decoder.decode(data, final=final)
            except UnicodeDecodeError as exc:
                raise InvalidFileContent("Only valid UTF-8 text files are supported") from exc
            if "\x00" in decoded:
                raise InvalidFileContent("Binary/NUL content is not allowed")

        try:
            with tempfile.NamedTemporaryFile(
                mode="wb", prefix=".upload-", suffix=".part", dir=target_dir, delete=False
            ) as output:
                temporary_path = Path(output.name)
                while chunk := source.read(self.chunk_bytes):
                    size += len(chunk)
                    if size > self.max_bytes:
                        raise FileTooLarge(f"File exceeds {self.max_bytes} bytes")
                    inspect_text(chunk)
                    checksum.update(chunk)
                    output.write(chunk)
                if size == 0:
                    raise EmptyFile("The file is empty")
                inspect_text(b"", final=True)

            version, count = validate_dataset(temporary_path, file_format)
            temporary_path.replace(target)
            return StoredFile(
                key=f"uploads/{target.name}",
                size=size,
                sha256=checksum.hexdigest(),
                schema_version=version,
                row_count=count,
            )
        finally:
            if temporary_path is not None:
                temporary_path.unlink(missing_ok=True)

    def delete(self, dataset_id: UUID, file_format: FileFormat) -> None:
        (self.root / "uploads" / f"{dataset_id}.{file_format}").unlink(missing_ok=True)
