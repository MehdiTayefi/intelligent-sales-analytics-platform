import csv
import json
import os
import subprocess
import sys
import tempfile
import unittest
from collections import Counter
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from scripts.catalog import CITIES, PRODUCTS
from scripts.generate_dataset import generate_dataset
from scripts.synthetic import FIELDS, GenerationConfig, SalesGenerator

ROOT = Path(__file__).resolve().parents[1]
CLI_ENV = {
    key: value
    for key, value in os.environ.items()
    if key not in {"STORAGE_DIR", "LOG_LEVEL", "MAX_UPLOAD_BYTES", "UPLOAD_CHUNK_BYTES"}
}
PRODUCT_MAP = {product.id: product for product in PRODUCTS}


class GeneratorTests(unittest.TestCase):
    def test_clean_schema_and_catalog(self) -> None:
        rows = list(SalesGenerator(GenerationConfig(rows=1000)).rows())
        self.assertEqual(len(rows), 1000)
        self.assertEqual(len({r["order_id"] for r in rows}), 1000)
        for row in rows:
            self.assertEqual(tuple(row), FIELDS)
            self.assertTrue(str(row["customer_id"]).startswith("CUS-"))
            product = PRODUCT_MAP[row["product_id"]]
            self.assertEqual(row["product_name"], product.name)
            self.assertEqual(row["category"], product.category)
            self.assertEqual(row["price"], product.price)
            self.assertGreater(Decimal(row["price"]), 0)
            self.assertIn(row["quantity"], range(1, 6))
            self.assertTrue(0 <= Decimal(row["discount"]) <= 1)
            self.assertIn(row["city"], CITIES)
            customer = int(row["customer_id"].split("-")[1])
            self.assertEqual(row["city"], CITIES[(customer - 1) % len(CITIES)])
            self.assertEqual(row["currency"], "EUR")
            self.assertIn(row["status"], ("completed", "cancelled", "refunded"))
            day = datetime.fromisoformat(row["order_date"]).date()
            self.assertTrue(date(2023, 1, 1) <= day <= date(2025, 12, 31))
            self.assertTrue(row["order_date"].endswith("Z"))

    def test_config_validation(self) -> None:
        for kwargs in (
            {"rows": 0},
            {"customers": 0},
            {"dirty_rate": -0.01},
            {"dirty_rate": float("nan")},
            {"dirty_rate": 1.01},
            {"start": date(2025, 1, 1), "end": date(2023, 1, 1)},
            {"anomaly_days": 1},
            {"profile": "patterned", "anomaly_days": 2000},
        ):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                GenerationConfig(**kwargs)

    def test_same_seed_reproduces_bytes_and_manifest(self) -> None:
        config = GenerationConfig(rows=500, profile="patterned", dirty_rate=0.1, anomaly_days=5)
        with tempfile.TemporaryDirectory() as tmp:
            a = Path(tmp) / "a.csv"
            b = Path(tmp) / "b.csv"
            self.assertEqual(generate_dataset(config, a), generate_dataset(config, b))
            self.assertEqual(a.read_bytes(), b.read_bytes())
            self.assertEqual(
                a.with_name(a.name + ".manifest.json").read_bytes(),
                b.with_name(b.name + ".manifest.json").read_bytes(),
            )

    def test_different_seeds_change_records(self) -> None:
        a = list(SalesGenerator(GenerationConfig(rows=100, seed=1)).rows())
        b = list(SalesGenerator(GenerationConfig(rows=100, seed=2)).rows())
        self.assertNotEqual(a, b)

    def test_exact_dirty_count_and_all_corruption_types(self) -> None:
        config = GenerationConfig(rows=2000, dirty_rate=0.29)
        generator = SalesGenerator(config)
        rows = list(generator.rows())
        seen = set()
        observed: Counter[str] = Counter()
        for row in rows:
            ident = row["order_id"]
            if ident in seen:
                observed["duplicate"] += 1
            elif not row["customer_id"]:
                observed["missing_customer"] += 1
            elif Decimal(row["price"]) < 0:
                observed["negative_price"] += 1
            elif row["quantity"] == 0:
                observed["zero_quantity"] += 1
            elif row["order_date"] == "not-a-date":
                observed["invalid_date"] += 1
            seen.add(ident)
        manifest = generator.manifest()
        self.assertEqual(len(rows), config.rows)
        self.assertEqual(manifest["dirty_rows"], 580)
        self.assertEqual(dict(observed), manifest["corruptions"])
        self.assertTrue(all(v > 0 for v in observed.values()))

    def test_all_dirty_and_single_row_edge_cases(self) -> None:
        for n in (1, 10):
            generator = SalesGenerator(GenerationConfig(rows=n, dirty_rate=1.0))
            self.assertEqual(len(list(generator.rows())), n)
            self.assertEqual(generator.manifest()["dirty_rows"], n)

    def test_patterned_profile_contains_monthly_seasonality(self) -> None:
        generator = SalesGenerator(
            GenerationConfig(
                rows=30_000,
                profile="patterned",
                start=date(2025, 1, 1),
                end=date(2025, 12, 31),
            )
        )
        months = Counter(str(r["order_date"])[5:7] for r in generator.rows())
        self.assertGreater(months["12"], months["01"] * 1.8)

    def test_anomalies_increase_demand_not_corruption(self) -> None:
        generator = SalesGenerator(
            GenerationConfig(
                rows=10_000,
                seed=42,
                profile="patterned",
                start=date(2025, 1, 1),
                end=date(2025, 1, 31),
                anomaly_days=1,
            )
        )
        counts = Counter(str(r["order_date"])[:10] for r in generator.rows())
        manifest = generator.manifest()
        anomaly = manifest["anomaly_dates"][0]
        other_avg = sum(counts[d] for d in counts if d != anomaly) / (len(counts) - 1)
        self.assertGreater(counts[anomaly], other_avg * 2.5)
        self.assertEqual(manifest["dirty_rows"], 0)

    def test_manifest_only_after_complete_and_one_shot(self) -> None:
        generator = SalesGenerator(GenerationConfig(rows=1))
        with self.assertRaises(RuntimeError):
            generator.manifest()
        list(generator.rows())
        self.assertEqual(generator.manifest()["rows"], 1)
        with self.assertRaises(RuntimeError):
            list(generator.rows())

    def test_cli_writes_output_and_manifest(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "nested" / "sample.csv"
            command = [
                sys.executable,
                str(ROOT / "scripts" / "generate_dataset.py"),
                "--rows",
                "100",
                "--seed",
                "42",
                "--output",
                str(output),
                "--profile",
                "patterned",
                "--dirty-rate",
                "0.05",
            ]
            subprocess.run(command, cwd=ROOT, env=CLI_ENV, check=True, capture_output=True)
            with output.open(newline="") as file:
                reader = csv.DictReader(file)
                self.assertEqual(tuple(reader.fieldnames), FIELDS)
                self.assertEqual(sum(1 for _ in reader), 100)
            manifest = json.loads(output.with_name(output.name + ".manifest.json").read_text())
            self.assertEqual(manifest["dirty_rows"], 5)

    def test_module_cli_writes_both_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "sales.csv"
            subprocess.run(
                [sys.executable, "-m", "scripts.generate_dataset", "--rows", "7"],
                cwd=ROOT,
                env={**CLI_ENV, "STORAGE_DIR": tmp},
                check=True,
                capture_output=True,
            )
            with output.open(encoding="utf-8", newline="") as stream:
                self.assertEqual(len(list(csv.DictReader(stream))), 7)
            manifest = output.with_suffix(".csv.manifest.json")
            self.assertEqual(json.loads(manifest.read_text(encoding="utf-8"))["rows"], 7)

    def test_cli_rejects_bad_input_without_writing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "invalid.csv"
            result = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "scripts.generate_dataset",
                    "--rows",
                    "0",
                    "--output",
                    str(output),
                ],
                cwd=ROOT,
                env=CLI_ENV,
                capture_output=True,
            )
            self.assertEqual(result.returncode, 2)
            self.assertIn(b"rows must be positive", result.stderr)
            self.assertFalse(output.exists())
            self.assertFalse(output.with_suffix(".csv.manifest.json").exists())

    
if __name__ == "__main__":
    unittest.main()
