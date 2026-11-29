"""Publisher row contracts, independent of Spark and Iceberg."""

import calendar
import hashlib
import math
import re
from .source import encoded

SYMBOLS = {None, "A", "B", "D", "E", "S"}


def validate_months(rows):
    seen = set()
    for row in rows:
        station, year, month = row["STATION_NUMBER"], row["YEAR"], row["MONTH"]
        if not isinstance(station, str) or not re.fullmatch(r"[0-9]{2}[A-Z]{2}[0-9]{3}", station):
            raise ValueError("Invalid HYDAT station identifier")
        if (
            type(year) is not int
            or type(month) is not int
            or not 2020 <= year <= 2024
            or not 1 <= month <= 12
        ):
            raise ValueError("Outside the frozen calendar cohort")
        key = station, year, month
        if key in seen:
            raise ValueError("Duplicate source station-month")
        seen.add(key)
        days = calendar.monthrange(year, month)[1]
        if row["NO_DAYS"] != days:
            raise ValueError("NO_DAYS differs from calendar length")
        for day in range(1, 32):
            value, symbol = row[f"FLOW{day}"], row[f"FLOW_SYMBOL{day}"]
            if symbol not in SYMBOLS:
                raise ValueError("Unknown publisher symbol")
            if value is not None and (type(value) not in (float, int) or not math.isfinite(value)):
                raise ValueError("Non-finite or non-numeric flow")
            if day > days and (value is not None or symbol is not None):
                raise ValueError("Value in a non-existent calendar day")
    return seen


def payload_hash(rows):
    return hashlib.sha256(
        b"".join(
            encoded(r)
            for r in sorted(rows, key=lambda r: (r["STATION_NUMBER"], r["YEAR"], r["MONTH"]))
        )
    ).hexdigest()
