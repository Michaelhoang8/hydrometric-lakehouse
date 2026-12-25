"""Check the flood estimates against a second method, a second copy of the records, and made-up rivers with known answers."""

import gzip
import json
import math
import random
import unittest
from itertools import combinations
from pathlib import Path

from floodmark import build, flood

ROOT = Path(__file__).resolve().parents[1]
SAVED = json.loads((ROOT / "floodmark/results.json").read_text(encoding="utf-8"))
PEAKS = flood.read()


def draw(curve, rng):
    """One year from a river that follows `curve` exactly."""
    at, scale, k = curve
    return at + scale / k * (1 - (-math.log(rng.random())) ** k)


def skew_of(k):
    return 2 * (1 - 3**-k) / (1 - 2**-k) - 3


class Records(unittest.TestCase):
    def test_peaks_match_the_daily_records_already_in_this_repo(self):
        checked = 0
        for year in range(2020, 2025):
            best = {}
            with gzip.open(ROOT / f"data/monthly-{year}.jsonl.gz", "rt", encoding="utf-8") as f:
                for line in f:
                    row = json.loads(line)
                    if row["STATION_NUMBER"] in PEAKS:
                        days = [
                            row[f"FLOW{d}"] for d in range(1, 32) if row.get(f"FLOW{d}") is not None
                        ]
                        best[row["STATION_NUMBER"]] = max(
                            [best.get(row["STATION_NUMBER"], 0), *days]
                        )
            for code, value in best.items():
                self.assertAlmostEqual(PEAKS[code][year] / value, 1, places=2)
                checked += 1
        self.assertGreaterEqual(checked, 25)

    def test_the_2013_flood_is_the_biggest_on_four_rivers(self):
        for code in ("05BH004", "05BB001", "05BJ004", "05BJ001"):
            self.assertEqual(max(PEAKS[code], key=PEAKS[code].get), 2013)


class Estimates(unittest.TestCase):
    def test_moments_match_their_definition(self):
        # L-moments are averages over every possible pair and trio of years.
        x = sorted(PEAKS["05BH004"].values())[::4]
        pairs = [b - a for a, b in combinations(x, 2)]
        trios = [a - 2 * b + c for a, b, c in combinations(x, 3)]
        spread = sum(pairs) / len(pairs) / 2
        centre, got, skew = flood.moments(x)
        self.assertAlmostEqual(centre, sum(x) / len(x))
        self.assertAlmostEqual(got, spread)
        self.assertAlmostEqual(skew, sum(trios) / len(trios) / 3 / spread)

    def test_shape_agrees_with_an_exact_solution(self):
        for code, peaks in PEAKS.items():
            centre, spread, skew = flood.moments(list(peaks.values()))
            low, high = -0.95, 0.95
            for _ in range(80):
                k = (low + high) / 2 or 1e-9
                low, high = (k, high) if skew_of(k) > skew else (low, k)
            scale = spread * k / ((1 - 2**-k) * math.gamma(1 + k))
            exact = (
                centre
                - scale * (1 - math.gamma(1 + k)) / k
                + scale / k * (1 - (-math.log(0.99)) ** k)
            )
            self.assertAlmostEqual(
                flood.flow(flood.fit(list(peaks.values())), 100) / exact, 1, delta=0.01, msg=code
            )

    def test_chance_undoes_flow(self):
        for curve in ((300, 90, -0.2), (300, 90, 0.15)):
            for years in (2, 50, 700):
                self.assertAlmostEqual(
                    1 / flood.chance(curve, flood.flow(curve, years)), years, places=4
                )
        self.assertEqual(flood.chance((300, 90, 0.5), 500), 0)

    def test_known_river_is_recovered_and_its_band_is_honest(self):
        rng, truth = random.Random(4), (300, 90, -0.12)
        big = flood.fit([draw(truth, rng) for _ in range(40000)])
        self.assertAlmostEqual(flood.flow(big, 100) / flood.flow(truth, 100), 1, delta=0.03)
        inside = 0
        for _ in range(120):
            low, high = flood.band([draw(truth, rng) for _ in range(100)], 100, 120, rng)
            inside += low <= flood.flow(truth, 100) <= high
        self.assertGreater(inside / 120, 0.7)

    def test_saved_results_and_page_are_current(self):
        fresh = build.results(rounds=20)
        self.assertEqual(fresh["checks"], {int(k): v for k, v in SAVED["checks"].items()})
        for a, b in zip(fresh["rivers"], SAVED["rivers"], strict=True):
            self.assertEqual(
                (a["peaks"], a["odds"], [s[:5] for s in a["steps"]]),
                (b["peaks"], b["odds"], [s[:5] for s in b["steps"]]),
            )
        text = json.dumps(SAVED, separators=(",", ":"))
        self.assertEqual(
            build.page(text),
            (ROOT / "floodmark/index.html").read_text(encoding="utf-8"),
            "run python -m floodmark.build",
        )


if __name__ == "__main__":
    unittest.main()
