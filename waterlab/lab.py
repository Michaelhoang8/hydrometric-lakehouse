"""Load reported lab results into a database, put them in the same units, and run every check."""

import csv
import gzip
import io
import math
import sqlite3
from pathlib import Path

HERE = Path(__file__).parent
CHECKS = ("blind", "blank", "twins", "parts", "dates", "late", "exact", "repeated")
TO_MICROGRAMS = {"mg/l": 1000.0, "ug/l": 1.0, "ng/l": 0.001, "pg/l": 0.000001}
# U.S. EPA aquatic life criteria for fresh water, long-term exposure, micrograms per litre.
# Cadmium, lead, nickel and zinc are at a hardness of 100 mg/L. Real limits shift with the water.
GUIDELINES = {"Cadmium": 0.72, "Lead": 2.5, "Mercury": 0.77, "Nickel": 52, "Zinc": 120, "Arsenic": 150, "Iron": 1000, "Chloride": 230_000}
# Longest wait between collecting and testing, in days (40 CFR 136, Table II).
HOLDING = {
    "Alkalinity, total": 14, "Ammonia-nitrogen": 28, "Chloride": 28, "Kjeldahl nitrogen": 28, "Nitrate + Nitrite": 28, "Orthophosphate": 2,
    "Phosphorus": 28, "Total dissolved solids": 7, "Total suspended solids": 7, "Turbidity": 2, "Sulfate": 28, "Mercury": 28, "Organic carbon": 28,
    "Arsenic": 180, "Cadmium": 180, "Copper": 180, "Iron": 180, "Lead": 180, "Nickel": 180, "Selenium": 180, "Zinc": 180,
}  # fmt: skip
# A few methods set their own limit. EPA method 1631 keeps low-level mercury for 90 days.
METHOD_HOLDING = {("Mercury", "1631"): 90, ("Mercury", "245.7"): 90}
FRACTIONS = {
    "Dissolved": "dissolved", "Filtered, lab": "dissolved", "Filtered, field": "dissolved", "Filterable": "dissolved",
    "Total": "total", "Total Recoverable": "total", "Recoverable": "total", "Unfiltered": "total",
}  # fmt: skip


def number(text: str) -> float | None:
    try:
        value = float(text.replace(",", ""))
    except ValueError:
        return None
    return value if math.isfinite(value) else None


def amount(text: str, unit: str) -> tuple[float | None, str]:
    """(value, base unit). "0.5 mg/l as N" and "500 ug/L" become the same thing, 500 micrograms."""
    unit = unit.lower().split(" ")[0]
    value = number(text)
    if unit in TO_MICROGRAMS:
        # Twelve significant digits hide the noise that multiplying leaves behind.
        return (None if value is None else float(f"{value * TO_MICROGRAMS[unit]:.12g}")), "ug/L"
    return value, unit.upper()


def detected(row: dict) -> bool | None:
    """Did the lab find it? None when the record does not say."""
    said = row["condition"].lower()
    if "above" in said or "detected not quantified" in said:
        return True
    if "not detected" in said or "below" in said or "between" in said:
        return False
    if said:
        return None
    if "U" in row["qualifier"].upper().split(";"):
        return False
    return True if number(row["value"]) is not None else None


def kind(text: str) -> str:
    if "Blank" in text:
        return "blank"
    if "Replicate" in text or "Duplicate" in text:
        return "duplicate"
    return "routine" if text.startswith("Sample") else "other"


def read(path: Path = HERE / "source/results.csv.gz") -> list[dict]:
    with gzip.open(path, "rb") as f:
        return list(csv.DictReader(io.TextIOWrapper(f, encoding="utf-8")))


def load(rows: list[dict]) -> sqlite3.Connection:
    db = sqlite3.connect(":memory:")
    db.row_factory = sqlite3.Row
    db.executescript(
        """CREATE TABLE result (id INTEGER PRIMARY KEY, org TEXT, sample TEXT, kind TEXT, place TEXT, taken TEXT, depth TEXT, substance TEXT,
             fraction TEXT, form TEXT, value TEXT, unit TEXT, condition TEXT, qualifier TEXT, limit_kind TEXT, limit_value TEXT, limit_unit TEXT,
             method TEXT, lab TEXT, tested TEXT, amount REAL, base TEXT, limit_amount REAL, found INTEGER);
           CREATE TABLE guideline (substance TEXT PRIMARY KEY, amount REAL);
           CREATE TABLE holding (substance TEXT PRIMARY KEY, days INTEGER);
           CREATE TABLE method_holding (substance TEXT, method TEXT, days INTEGER);"""
    )
    db.executemany("INSERT INTO guideline VALUES (?,?)", GUIDELINES.items())
    db.executemany("INSERT INTO holding VALUES (?,?)", HOLDING.items())
    db.executemany("INSERT INTO method_holding VALUES (?,?,?)", [(s, m, d) for (s, m), d in METHOD_HOLDING.items()])
    for i, r in enumerate(rows, 1):
        value, base = amount(r["value"], r["unit"])
        limit, limit_base = amount(r["limit_value"], r["limit_unit"] or r["unit"])
        found = detected(r)
        db.execute(
            f"INSERT INTO result VALUES ({','.join('?' * 24)})",
            (i, r["org"], r["sample"], kind(r["kind"]), r["place"], r["taken"], r["depth"], r["substance"], FRACTIONS.get(r["fraction"], r["fraction"]),
             r["form"], r["value"], r["unit"], r["condition"], r["qualifier"], r["limit_kind"], r["limit_value"], r["limit_unit"], r["method"], r["lab"],
             r["tested"], value, base or limit_base, limit if limit_base == (base or limit_base) or not base else None, found),
        )  # fmt: skip
    db.execute("CREATE INDEX same ON result (org, taken, substance, place)")
    db.executescript((HERE / "checks.sql").read_text(encoding="utf-8"))
    return db


def flags(db: sqlite3.Connection) -> dict[str, dict[int, str]]:
    return {name: {r["id"]: r["why"] for r in db.execute(f"SELECT id, why FROM {name}")} for name in CHECKS}
