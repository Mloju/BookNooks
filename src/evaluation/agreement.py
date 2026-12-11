"""Small, dependency-free statistics used by the human-review summary."""

from __future__ import annotations

import random
from itertools import combinations
from statistics import mean


def krippendorff_alpha(units: list[list], metric: str = "interval") -> float | None:
    """Krippendorff's alpha. `units` = one list of values per rated item (missing values omitted).

    metric="interval" for 1-5 ratings, "nominal" for categories. Items with < 2 values are ignored.
    Returns None when agreement is undefined (fewer than two pairable values or no variation).
    """
    delta = (lambda a, b: (a - b) ** 2) if metric == "interval" else (lambda a, b: 0.0 if a == b else 1.0)
    units = [u for u in units if len(u) >= 2]
    values = [v for u in units for v in u]
    n = len(values)
    if n < 2:
        return None
    observed = sum(sum(delta(a, b) for i, a in enumerate(u) for j, b in enumerate(u) if i != j) / (len(u) - 1)
                   for u in units) / n
    expected = sum(delta(a, b) for i, a in enumerate(values) for j, b in enumerate(values) if i != j) / (n * (n - 1))
    return None if expected == 0 else round(1 - observed / expected, 4)


def _ranks(values: list[float]) -> list[float]:
    order = sorted(range(len(values)), key=lambda i: values[i])
    ranks = [0.0] * len(values)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and values[order[j + 1]] == values[order[i]]:
            j += 1
        for k in range(i, j + 1):
            ranks[order[k]] = (i + j) / 2 + 1
        i = j + 1
    return ranks


def spearman(x: list[float], y: list[float]) -> float | None:
    if len(x) < 3 or len(x) != len(y):
        return None
    rx, ry = _ranks(x), _ranks(y)
    mx, my = mean(rx), mean(ry)
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    den = (sum((a - mx) ** 2 for a in rx) * sum((b - my) ** 2 for b in ry)) ** 0.5
    return None if den == 0 else round(num / den, 4)


def bootstrap_mean_ci(values: list[float], resamples: int = 2000, seed: int = 20261127) -> list[float] | None:
    """95% percentile bootstrap interval for the mean (seeded, so reruns give the same numbers)."""
    if len(values) < 2:
        return None
    rng = random.Random(seed)
    means = sorted(mean(rng.choices(values, k=len(values))) for _ in range(resamples))
    return [round(means[int(0.025 * resamples)], 2), round(means[int(0.975 * resamples) - 1], 2)]


def jaccard(a: set, b: set) -> float:
    union = a | b
    return 1.0 if not union else len(a & b) / len(union)


def pairwise_rating_agreement(by_item: dict[str, dict[str, float]]) -> dict:
    """Exact and within-one-point agreement over every reviewer pair that rated the same item."""
    exact = within_one = pairs = 0
    for ratings in by_item.values():
        for a, b in combinations(sorted(ratings), 2):
            pairs += 1
            exact += ratings[a] == ratings[b]
            within_one += abs(ratings[a] - ratings[b]) <= 1
    if not pairs:
        return {"reviewer_pairs_on_same_item": 0, "exact_agreement": None, "within_one_point": None}
    return {"reviewer_pairs_on_same_item": pairs, "exact_agreement": round(exact / pairs, 4),
            "within_one_point": round(within_one / pairs, 4)}
