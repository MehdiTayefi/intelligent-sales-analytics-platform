import argparse
import csv
import json
import logging
import sys
import tempfile
from datetime import date
from pathlib import Path
from typing import TextIO

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.config import Settings
from app.core.logging import configure_logging
from scripts.synthetic import GenerationConfig, SalesGenerator

logger = logging.getLogger(__name__)


def _write_rows(file: TextIO, generator: SalesGenerator, suffix: str) -> None:
    if suffix == ".csv":
        writer = csv.DictWriter(file, fieldnames=generator.fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(generator.rows())
        return

    file.write("[\n")
    for index, row in enumerate(generator.rows()):
        if index:
            file.write(",\n")
        file.write(json.dumps(row, ensure_ascii=False))
    file.write("\n]\n")


def generate_dataset(config: GenerationConfig, output: Path) -> dict:
    output = Path(output)
    suffix = output.suffix.lower()
    if suffix not in (".csv", ".json"):
        raise ValueError("output must end in .csv or .json")
    output.parent.mkdir(parents=True, exist_ok=True)
    manifest_path = output.with_name(output.name + ".manifest.json")
    generator = SalesGenerator(config)
    data_tmp: Path | None = None
    manifest_tmp: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", newline="", dir=output.parent, delete=False
        ) as file:
            data_tmp = Path(file.name)
            _write_rows(file, generator, suffix)
        manifest = generator.manifest()
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", newline="", dir=output.parent, delete=False
        ) as file:
            manifest_tmp = Path(file.name)
            json.dump(manifest, file, indent=2, sort_keys=True)
            file.write("\n")
        data_tmp.replace(output)
        manifest_tmp.replace(manifest_path)
        return manifest
    finally:
        if data_tmp is not None:
            data_tmp.unlink(missing_ok=True)
        if manifest_tmp is not None:
            manifest_tmp.unlink(missing_ok=True)


def build_parser(settings: Settings) -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rows", type=int, default=1000)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--output", type=Path, default=settings.storage_dir / "sales.csv")
    parser.add_argument("--start", type=date.fromisoformat, default=date(2023, 1, 1))
    parser.add_argument("--end", type=date.fromisoformat, default=date(2025, 12, 31))
    parser.add_argument("--profile", choices=("uniform", "patterned", "retail"), default="uniform")
    parser.add_argument("--customers", type=int, default=10_000)
    parser.add_argument("--dirty-rate", type=float, default=0.0)
    parser.add_argument("--anomaly-days", type=int, default=0)
    return parser


def main(argv: list[str] | None = None) -> int:
    try:
        settings = Settings.from_env()
    except ValueError as exc:
        print(f"Configuration error: {exc}", file=sys.stderr)
        return 2
    configure_logging(settings.log_level)
    parser = build_parser(settings)
    args = parser.parse_args(argv)
    try:
        config = GenerationConfig(
            rows=args.rows,
            seed=args.seed,
            start=args.start,
            end=args.end,
            profile=args.profile,
            customers=args.customers,
            dirty_rate=args.dirty_rate,
            anomaly_days=args.anomaly_days,
        )
        manifest = generate_dataset(config, args.output)
    except ValueError as exc:
        parser.error(str(exc))
    except OSError as exc:
        logger.error("Dataset generation failed: %s", exc)
        return 1
    logger.info(
        "Generated %s records (%s dirty) at %s",
        manifest["rows"],
        manifest["dirty_rows"],
        args.output,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
