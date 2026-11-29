"""Reconcile the committed, reviewable report without Spark or Docker."""

import calendar
from collections import defaultdict
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from lakehouse.reference import expected, verify_monthly
from lakehouse.serve import load_bundle
from lakehouse.source import ROOT, sha, verify


def check():
    manifest, rows = verify()
    bundle = load_bundle()
    run = json.loads(bundle["/api/run.json"])
    if run["source_manifest_sha256"] != sha(ROOT / "data/manifest.json"):
        raise ValueError("Report references another source manifest")
    counts, reference = expected(rows)
    if run["counts"] != counts:
        raise ValueError("Run counts / canonical hash differ from original source")
    verified_months = verify_monthly(reference, json.loads(bundle["/api/monthly.json"]))
    expected_series = defaultdict(list)
    for row in sorted(rows, key=lambda r: (r["STATION_NUMBER"], r["YEAR"], r["MONTH"])):
        for day in range(1, calendar.monthrange(row["YEAR"], row["MONTH"])[1] + 1):
            expected_series[row["STATION_NUMBER"]].append(
                [
                    f"{row['YEAR']}-{row['MONTH']:02d}-{day:02d}",
                    row[f"FLOW{day}"],
                    row[f"FLOW_SYMBOL{day}"],
                ]
            )
    actual_series = {name: data for name, data in bundle.items() if name.startswith("/api/series/")}
    if len(actual_series) != len(expected_series):
        raise ValueError("Unexpected report station membership")
    for station, expected_rows in expected_series.items():
        actual = json.loads(actual_series[f"/api/series/{station}.json"])
        if actual != expected_rows:
            raise ValueError(f"Displayed station series differs from source: {station}")
    print(
        json.dumps(
            {
                "passed": True,
                "stations": len(expected_series),
                "displayed_daily_rows": counts["daily_rows"],
                **verified_months,
            }
        )
    )


if __name__ == "__main__":
    check()
