import bisect
import math
import random
from collections import Counter
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from typing import Iterator, Literal

from scripts.catalog import CITIES, PRODUCTS
from scripts.demand import CustomerMix, basket_size, holiday

FIELDS = (
    "order_id",
    "customer_id",
    "product_id",
    "product_name",
    "category",
    "price",
    "quantity",
    "discount",
    "city",
    "currency",
    "status",
    "order_date",
)
RETAIL_FIELDS = (*FIELDS, "customer_segment", "holiday")
Row = dict[str, str | int]
Profile = Literal["uniform", "patterned", "retail"]

MONTH_WEIGHTS = (0.75, 0.72, 0.85, 0.90, 0.95, 1.0, 0.95, 0.95, 1.05, 1.10, 1.55, 1.75)
DISCOUNTS = ("0.00", "0.05", "0.10", "0.15", "0.20", "0.30")
CORRUPTIONS = ("missing_customer", "negative_price", "zero_quantity", "invalid_date", "duplicate")


@dataclass(frozen=True, slots=True)
class GenerationConfig:
    rows: int = 1000
    seed: int = 42
    start: date = date(2023, 1, 1)
    end: date = date(2025, 12, 31)
    profile: Profile = "uniform"
    customers: int = 10_000
    dirty_rate: float = 0.0
    anomaly_days: int = 0

    def __post_init__(self) -> None:
        if self.rows < 1:
            raise ValueError("rows must be positive")
        if self.customers < 1:
            raise ValueError("customers must be positive")
        if self.start > self.end:
            raise ValueError("start must be on or before end")
        if self.profile not in ("uniform", "patterned", "retail"):
            raise ValueError("profile must be uniform, patterned or retail")
        if not math.isfinite(self.dirty_rate) or not 0 <= self.dirty_rate <= 1:
            raise ValueError("dirty_rate must be between 0 and 1")
        days = (self.end - self.start).days + 1
        if not 0 <= self.anomaly_days <= days:
            raise ValueError("anomaly_days must be between 0 and the number of dates")
        if self.anomaly_days and self.profile == "uniform":
            raise ValueError("anomaly_days requires the patterned or retail profile")

    @property
    def dirty_count(self) -> int:
        return int(Decimal(str(self.dirty_rate)) * self.rows)


class SalesGenerator:
    def __init__(self, config: GenerationConfig) -> None:
        self.config = config
        retail = config.profile == "retail"
        self.fields = RETAIL_FIELDS if retail else FIELDS
        self.mix = CustomerMix(config.customers, config.seed) if retail else None
        self.segment_rows: Counter[str] = Counter()
        self._data_rng = random.Random(config.seed)
        self._dirty_rng = random.Random(config.seed ^ 0xD17)
        anomaly_rng = random.Random(config.seed ^ 0xA110)
        n_days = (config.end - config.start).days + 1
        self.anomalies = frozenset(anomaly_rng.sample(range(n_days), config.anomaly_days))
        self._dates = [config.start + timedelta(days=i) for i in range(n_days)]
        self._date_text = [d.isoformat() for d in self._dates]
        self._date_cumulative: list[float] = []
        total = 0.0
        for i, day in enumerate(self._dates):
            weight = 1.0
            if config.profile != "uniform":
                growth = 1.0 + 0.10 * i / 365.25
                weekday = 1.20 if day.weekday() >= 5 else 1.0
                weight = MONTH_WEIGHTS[day.month - 1] * growth * weekday
                if retail and holiday(day) != "none":
                    weight *= 2.0
                if i in self.anomalies:
                    weight *= 4.0
            total += weight
            self._date_cumulative.append(total)
        self._product_weights = tuple(product.popularity for product in PRODUCTS)
        self.corruptions: Counter[str] = Counter()
        self._consumed = False
        self._finished = False

    def _clean_row(self, i: int) -> Row:
        rng = self._data_rng
        date_index = bisect.bisect_right(
            self._date_cumulative, rng.random() * self._date_cumulative[-1]
        )
        day = self._dates[date_index]
        if self.mix is None:
            customer, segment = rng.randint(1, self.config.customers), None
        else:
            customer, segment = self.mix.sample(rng)
        product = rng.choices(PRODUCTS, weights=self._product_weights, k=1)[0]
        if self.config.profile != "uniform" and day.month in (11, 12):
            discount_weights = (30, 10, 15, 15, 20, 10)
        else:
            discount_weights = (67, 10, 10, 6, 5, 2)
        discount = rng.choices(DISCOUNTS, weights=discount_weights, k=1)[0]
        status = rng.choices(("completed", "cancelled", "refunded"), (94, 4, 2), k=1)[0]
        timestamp = (
            f"{self._date_text[date_index]}T{rng.randrange(24):02}:"
            f"{rng.randrange(60):02}:{rng.randrange(60):02}Z"
        )
        quantity = (
            basket_size(rng, segment, discount)
            if segment is not None
            else rng.choices((1, 2, 3, 4, 5), (65, 22, 9, 3, 1), k=1)[0]
        )
        row: Row = {
            "order_id": f"ORD-{i + 1:09d}",
            "customer_id": f"CUS-{customer:06d}",
            "product_id": product.id,
            "product_name": product.name,
            "category": product.category,
            "price": product.price,
            "quantity": quantity,
            "discount": discount,
            "city": CITIES[(customer - 1) % len(CITIES)],
            "currency": "EUR",
            "status": status,
            "order_date": timestamp,
        }
        if segment is not None:
            row.update(customer_segment=segment, holiday=holiday(day))
        return row
    
    def rows(self) -> Iterator[Row]:
        if self._consumed:
            raise RuntimeError("SalesGenerator is single-use; create a new instance")
        self._consumed = True
        dirty_remaining = self.config.dirty_count
        previous_clean: Row | None = None
        for i in range(self.config.rows):
            row = self._clean_row(i)
            remaining = self.config.rows - i
            if dirty_remaining and self._dirty_rng.randrange(remaining) < dirty_remaining:
                choices = CORRUPTIONS if previous_clean is not None else CORRUPTIONS[:-1]
                kind = self._dirty_rng.choice(choices)
                if kind == "duplicate":
                    assert previous_clean is not None
                    row = previous_clean.copy()
                elif kind == "missing_customer":
                    row["customer_id"] = ""
                elif kind == "negative_price":
                    row["price"] = f"-{row['price']}"
                elif kind == "zero_quantity":
                    row["quantity"] = 0
                elif kind == "invalid_date":
                    row["order_date"] = "not-a-date"
                self.corruptions[kind] += 1
                dirty_remaining -= 1
            else:
                previous_clean = row.copy()
            if self.mix is not None:
                self.segment_rows[str(row["customer_segment"])] += 1
            yield row
        self._finished = True

    def manifest(self) -> dict:
        if not self._finished:
            raise RuntimeError("manifest must be requested after consuming all rows")
        cfg = self.config
        report = {
            "schema_version": 2 if self.mix is not None else 1,
            "rows": cfg.rows,
            "seed": cfg.seed,
            "start": cfg.start.isoformat(),
            "end": cfg.end.isoformat(),
            "profile": cfg.profile,
            "customers": cfg.customers,
            "dirty_rate": cfg.dirty_rate,
            "dirty_rows": sum(self.corruptions.values()),
            "clean_rows": cfg.rows - sum(self.corruptions.values()),
            "corruptions": {kind: self.corruptions[kind] for kind in CORRUPTIONS},
            "anomaly_dates": [self._date_text[i] for i in sorted(self.anomalies)],
        }
        if self.mix is not None:
            report["segment_rows"] = dict(self.segment_rows)
            report["holiday_dates"] = [d.isoformat() for d in self._dates if holiday(d) != "none"]
        return report
