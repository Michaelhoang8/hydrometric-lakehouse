"""Independent Python calendar expansion and exact float-level reconciliation.

This module imports no Spark/Iceberg code. It reads the frozen publisher rows and
the actual Spark CSV export; both must agree at every station/date, including nulls.
"""

import calendar
from collections import Counter, defaultdict
import csv
from datetime import date
import hashlib
import math
from pathlib import Path

from .source import encoded


def canonical(station, day, value, symbol, row_hash):
    return f"{station}|{day}|{float(value).hex() if value is not None else 'NULL'}|{symbol or ''}|{row_hash}\n".encode(
        "ascii"
    )


def expected(rows):
    digest = hashlib.sha256()
    counts = Counter()
    monthly = {}
    for row in sorted(rows, key=lambda r: (r["STATION_NUMBER"], r["YEAR"], r["MONTH"])):
        fingerprint = hashlib.sha256(encoded(row)).hexdigest()
        values = []
        for day in range(1, calendar.monthrange(row["YEAR"], row["MONTH"])[1] + 1):
            value, symbol = row[f"FLOW{day}"], row[f"FLOW_SYMBOL{day}"]
            timestamp = date(row["YEAR"], row["MONTH"], day).isoformat()
            digest.update(canonical(row["STATION_NUMBER"], timestamp, value, symbol, fingerprint))
            counts["daily_rows"] += 1
            counts["missing" if value is None else "observed"] += 1
            counts["negative"] += value is not None and value < 0
            counts["symbol_" + (symbol or "unflagged")] += 1
            if value is not None:
                values.append(value)
        monthly[(row["STATION_NUMBER"], f"{row['YEAR']}-{row['MONTH']:02d}")] = {
            "observed": len(values),
            "mean": math.fsum(values) / len(values) if values else None,
        }
    return {"row_sha256": digest.hexdigest(), **counts}, monthly


def reconcile(rows, csv_path, output):
    reference, monthly = expected(rows)
    digest = hashlib.sha256()
    counts = Counter()
    series = defaultdict(list)
    seen = set()
    with Path(csv_path).open(newline="", encoding="utf-8") as stream:
        for row in csv.DictReader(stream):
            value = float(row["discharge_m3s"]) if row["discharge_m3s"] else None
            if value is not None and not math.isfinite(value):
                raise ValueError("Non-finite exported reading")
            station, day = row["station_id"], row["observed_date"]
            key = (station, day)
            if key in seen:
                raise ValueError("Duplicate exported daily key")
            seen.add(key)
            symbol = row.get("quality_symbol", row.get("symbol")) or None
            digest.update(canonical(station, day, value, symbol, row["source_row_sha256"]))
            counts["daily_rows"] += 1
            counts["missing" if value is None else "observed"] += 1
            counts["negative"] += value is not None and value < 0
            counts["symbol_" + (symbol or "unflagged")] += 1
            series[station].append([day, value, symbol])
    actual = {"row_sha256": digest.hexdigest(), **counts}
    if actual != reference:
        raise ValueError(f"Independent daily reconciliation failed: {actual} != {reference}")
    # Review artifacts use the verified actual Spark export, not the reference data.
    folder = Path(output) / "series"
    folder.mkdir(parents=True, exist_ok=True)
    for station, values in series.items():
        (folder / f"{station}.json").write_bytes(encoded(values))
    return actual, monthly


def verify_monthly(reference, actual):
    found = set()
    maximum_error = 0.0
    for row in actual:
        key = row["station_id"], row["month"]
        if key in found or key not in reference:
            raise ValueError("Unexpected or duplicate monthly aggregate")
        found.add(key)
        target = reference[key]
        if row["observed"] != target["observed"]:
            raise ValueError("Observed-day denominator mismatch")
        if target["mean"] is None:
            if row["mean_m3s"] is not None:
                raise ValueError("All-null month was converted into a numeric mean")
        elif not math.isclose(row["mean_m3s"], target["mean"], rel_tol=1e-12, abs_tol=1e-12):
            raise ValueError("Monthly mean differs from independent fsum")
        else:
            maximum_error = max(maximum_error, abs(row["mean_m3s"] - target["mean"]))
    if found != reference.keys():
        raise ValueError("Monthly aggregate missing source months")
    return {
        "monthly_groups_checked": len(found),
        "maximum_absolute_mean_error_m3s": maximum_error,
    }
