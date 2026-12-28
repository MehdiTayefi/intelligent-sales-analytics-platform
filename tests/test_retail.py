import csv
import json
import unittest
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path
from statistics import mean
from tempfile import TemporaryDirectory

from scripts.generate_dataset import generate_dataset, main
from scripts.synthetic import FIELDS, RETAIL_FIELDS, GenerationConfig, SalesGenerator


class RetailTests(unittest.TestCase):
    def test_customer_behavior(self):
        config = GenerationConfig(rows=12000, profile="retail", customers=100)
        customers, orders = {}, Counter()
        baskets = defaultdict(list)
        for row in SalesGenerator(config).rows():
            customer, segment = row["customer_id"], row["customer_segment"]
            self.assertEqual(customers.setdefault(customer, segment), segment)
            orders[segment] += 1
            baskets[row["discount"]].append(row["quantity"])
        counts = Counter(customers.values())
        rates = {s: orders[s] / counts[s] for s in counts}
        self.assertGreater(rates["loyal"], rates["regular"])
        self.assertGreater(rates["regular"], rates["occasional"])
        self.assertGreater(mean(baskets["0.30"]), mean(baskets["0.00"]) + 0.5)

    def test_holiday_demand(self):
        cfg = GenerationConfig(
            rows=3000, profile="retail", start=date(2025, 12, 24), end=date(2025, 12, 25)
        )
        gen = SalesGenerator(cfg)
        counts = Counter(row["holiday"] for row in gen.rows())
        self.assertGreater(counts["christmas"], 1.6 * counts["none"])
        self.assertEqual(gen.manifest()["holiday_dates"], ["2025-12-25"])
        self.assertEqual(gen.manifest()["anomaly_dates"], [])
        self.assertEqual(gen.manifest()["dirty_rows"], 0)

    def test_reproducible_exports(self):
        cfg = GenerationConfig(rows=500, profile="retail", dirty_rate=0.1, anomaly_days=3)
        with TemporaryDirectory() as tmp:
            csv_path, first, second = [Path(tmp) / n for n in ("a.csv", "a.json", "b.json")]
            report = generate_dataset(cfg, csv_path)
            self.assertEqual(report, generate_dataset(cfg, first))
            generate_dataset(cfg, second)
            self.assertEqual(first.read_bytes(), second.read_bytes())
            saved = first.with_suffix(".json.manifest.json")
            self.assertEqual(json.loads(saved.read_text(encoding="utf-8")), report)
            rows = json.loads(first.read_text(encoding="utf-8"))
            self.assertEqual(len(rows), 500)
            self.assertEqual(tuple(rows[0]), RETAIL_FIELDS)
            with csv_path.open(encoding="utf-8", newline="") as stream:
                for record, row in zip(csv.DictReader(stream), rows, strict=True):
                    record["quantity"] = int(record["quantity"])
                    self.assertEqual(record, row)
            self.assertEqual(report["schema_version"], 2)
            self.assertEqual(report["dirty_rows"], 50)
            self.assertEqual(len(report["anomaly_dates"]), 3)
            self.assertEqual(report["segment_rows"], Counter(r["customer_segment"] for r in rows))

    def test_legacy_profiles(self):
        for profile in ("uniform", "patterned"):
            gen = SalesGenerator(GenerationConfig(rows=1, profile=profile))
            self.assertEqual(tuple(list(gen.rows())[0]), FIELDS)
            self.assertEqual(gen.manifest()["schema_version"], 1)

    def test_invalid_suffix_preserves_existing_file(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "orders.txt"
            path.write_bytes(b"keep")
            with self.assertRaisesRegex(ValueError, "output"):
                generate_dataset(GenerationConfig(), path)
            self.assertEqual(path.read_bytes(), b"keep")

    def test_cli_json(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "one.json"
            args = ["--profile", "retail", "--rows", "1", "--output", str(path)]
            self.assertEqual(main(args), 0)
            rows = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(len(rows), 1)
            self.assertEqual(tuple(rows[0]), RETAIL_FIELDS)
