import random
from datetime import date

import numpy as np

SEGMENTS = ("occasional", "regular", "loyal")
HOLIDAYS = {(1, 1): "new_year", (12, 25): "christmas", (12, 26): "christmas"}


class CustomerMix:
    def __init__(self, customers: int, seed: int) -> None:
        rng = np.random.default_rng(seed % (1 << 64))
        self.groups = rng.choice(3, size=customers, p=[0.60, 0.30, 0.10])
        frequency = np.array([1, 3, 6], dtype=np.int64)
        self.cumulative = np.cumsum(frequency[self.groups]).tolist()

    def sample(self, rng: random.Random) -> tuple[int, str]:
        index = rng.choices(range(len(self.groups)), cum_weights=self.cumulative)[0]
        return index + 1, SEGMENTS[self.groups[index]]


def holiday(day: date) -> str:
    return HOLIDAYS.get((day.month, day.day), "none")


def basket_size(rng: random.Random, segment: str, discount: str) -> int:
    base = {"occasional": 0.06, "regular": 0.13, "loyal": 0.20}
    probability = base[segment] + 0.8 * float(discount)
    return 1 + rng.binomialvariate(4, probability)
