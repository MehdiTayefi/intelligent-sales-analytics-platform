import codecs
import csv
from pathlib import Path

import ijson

from app.core.errors import InvalidFileContent
from app.schemas.dataset import FileFormat
from app.schemas.sales import RETAIL_FIELDS, SCHEMAS


def _version(keys: list[str]) -> int:
    columns = frozenset(keys)
    if len(columns) != len(keys) or columns not in SCHEMAS:
        raise InvalidFileContent("Expected unique sales columns for schema 1 or 2")
    return SCHEMAS[columns]


def _csv(path: Path) -> tuple[int, int]:
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream, strict=True)
        header = next(reader, [])
        version = _version(header)
        count = 0
        for count, row in enumerate(reader, 1):
            if len(row) != len(header):
                raise InvalidFileContent(f"Wrong column count in CSV record {count}")
        return version, count


def _json(path: Path) -> tuple[int, int]:
    with path.open("rb") as stream:
        if stream.peek(3)[:3] == codecs.BOM_UTF8:
            stream.read(3)
        events = ijson.basic_parse(stream)
        if next(events)[0] != "start_array":
            raise InvalidFileContent("Expected a JSON array of sales objects")
        version = count = 0
        for event, _ in events:
            if event == "end_array":
                if next(events, None) is not None:
                    raise InvalidFileContent("Unexpected data after JSON array")
                return version, count
            if event != "start_map":
                raise InvalidFileContent(f"Expected an object at record {count + 1}")
            keys = []
            for token, key in events:
                if token == "end_map":
                    break
                if len(keys) >= len(RETAIL_FIELDS):
                    raise InvalidFileContent(f"Too many fields in JSON record {count + 1}")
                if token != "map_key" or next(events)[0] not in ("string", "number", "null"):
                    raise InvalidFileContent(f"Invalid value in JSON record {count + 1}")
                keys.append(key)
            current = _version(keys)
            if count and current != version:
                raise InvalidFileContent(f"Mixed schemas at JSON record {count + 1}")
            version = current
            count += 1
        raise InvalidFileContent("Unclosed JSON array")


def validate_dataset(path: Path, file_format: FileFormat) -> tuple[int, int]:
    try:
        version, count = _csv(path) if file_format == "csv" else _json(path)
    except (
        csv.Error,
        ijson.JSONError,
        UnicodeError,
        StopIteration,
        ValueError,
        OverflowError,
    ) as exc:
        raise InvalidFileContent(f"Malformed {file_format.upper()} dataset") from exc
    if not count:
        raise InvalidFileContent("At least one sales record is required")
    return version, count
