"""Estimate how big a rare flood is from a river's yearly peaks, and how sure that estimate can be."""

import csv
import math
import random
from pathlib import Path

HERE = Path(__file__).parent
RIVERS = {
    "05BH004": "Bow River at Calgary",
    "05BB001": "Bow River at Banff",
    "05BJ004": "Elbow River at Bragg Creek",
    "05BJ001": "Elbow River below Glenmore Dam",
    "05AA008": "Crowsnest River at Frank",
    "08MF005": "Fraser River at Hope",
}


def read() -> dict[str, dict[int, float]]:
    """The highest daily average flow of each year, in cubic metres a second."""
    peaks: dict[str, dict[int, float]] = {k: {} for k in RIVERS}
    with (HERE / "peaks.csv").open(encoding="utf-8") as f:
        for row in csv.DictReader(f):
            peaks[row["station"]][int(row["year"])] = float(row["flow"])
    return peaks


def moments(flows: list[float]) -> tuple[float, float, float]:
    """The first two L-moments and the L-skewness. They lean on extreme years less than ordinary averages of squares do."""
    x, n = sorted(flows), len(flows)
    b0 = sum(x) / n
    b1 = sum(i * v for i, v in enumerate(x)) / (n * (n - 1))
    b2 = sum(i * (i - 1) * v for i, v in enumerate(x)) / (n * (n - 1) * (n - 2))
    spread = 2 * b1 - b0
    return b0, spread, (6 * b2 - 6 * b1 + b0) / spread


def fit(flows: list[float]) -> tuple[float, float, float]:
    """Fit the generalized extreme value curve, using Hosking's formula for its shape."""
    centre, spread, skew = moments(flows)
    c = 2 / (3 + skew) - math.log(2) / math.log(3)
    k = 7.8590 * c + 2.9554 * c * c
    if abs(k) < 1e-6:
        k = 1e-6
    g = math.gamma(1 + k)
    scale = spread * k / ((1 - 2**-k) * g)
    return centre - scale * (1 - g) / k, scale, k


def flow(curve: tuple[float, float, float], years: float) -> float:
    """The flow that has a 1 in `years` chance of being passed in any one year."""
    at, scale, k = curve
    return at + scale / k * (1 - (-math.log(1 - 1 / years)) ** k)


def chance(curve: tuple[float, float, float], size: float) -> float:
    """The chance that any one year passes `size`."""
    at, scale, k = curve
    inside = 1 - k * (size - at) / scale
    if inside <= 0:
        return 0.0 if k > 0 else 1.0
    return 1 - math.exp(-(inside ** (1 / k)))


def band(flows: list[float], years: float, rounds: int, rng: random.Random) -> tuple[float, float]:
    """Redraw the record many times and refit. Nine estimates in ten land inside this range."""
    tries = sorted(flow(fit(rng.choices(flows, k=len(flows))), years) for _ in range(rounds))
    return tries[round(0.05 * (rounds - 1))], tries[round(0.95 * (rounds - 1))]


def lately(peaks: dict[int, float], years: float, first: int = 30) -> tuple[int, int]:
    """Stand in each year after the first thirty, estimate from the past alone, and count how often that year beat it."""
    order = sorted(peaks)
    beaten = sum(
        peaks[y] > flow(fit([peaks[z] for z in order[:i]]), years)
        for i, y in enumerate(order)
        if i >= first
    )
    return beaten, max(0, len(order) - first)
