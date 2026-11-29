"""Freeze original SQLite rows. No imputation, rounding or invented observations."""

import argparse
import calendar
import gzip
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import tempfile
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parents[1]
URL = "https://collaboration.cmc.ec.gc.ca/cmc/hydrometrics/www/Hydat_sqlite3_20261019.zip"
ZIP_SHA = "644d0b262963a0dd48ac25cd960d3194f02d993eed9aba8cf84f99523c602ed4"
DB_SHA = "a2c84de258187fb91645beea56b954c4b7bd363786660c21bf48b78cb7ec315a"
SELECTION = """SELECT f.* FROM DLY_FLOWS f JOIN STATIONS s USING (STATION_NUMBER)
WHERE s.PROV_TERR_STATE_LOC = 'AB' AND f.YEAR BETWEEN 2020 AND 2024
ORDER BY f.STATION_NUMBER, f.YEAR, f.MONTH"""


def sha(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        while chunk := stream.read(1024 * 1024):
            digest.update(chunk)
    return digest.hexdigest()


def encoded(value):
    return (
        json.dumps(
            value,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        )
        + "\n"
    ).encode("utf-8")


def save_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_bytes(
        (json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode("utf-8")
    )
    os.replace(temporary, path)


def rehydrate():
    cache = ROOT / ".cache"
    cache.mkdir(exist_ok=True)
    archive = cache / URL.rsplit("/", 1)[-1]
    if not archive.exists() or sha(archive) != ZIP_SHA:
        with urllib.request.urlopen(URL, timeout=90) as response:
            with tempfile.NamedTemporaryFile(dir=cache, delete=False) as stream:
                stage = Path(stream.name)
                while chunk := response.read(1024 * 1024):
                    stream.write(chunk)
        if sha(stage) != ZIP_SHA:
            stage.unlink()
            raise ValueError(
                "Publisher archive differs from the frozen release; accepted inputs unchanged"
            )
        os.replace(stage, archive)
    folder = cache / "hydat"
    folder.mkdir(exist_ok=True)
    database = folder / "Hydat.sqlite3"
    if not database.exists() or sha(database) != DB_SHA:
        with zipfile.ZipFile(archive) as z:
            name = next(n for n in z.namelist() if Path(n).name == "Hydat.sqlite3")
            with z.open(name) as src, database.with_suffix(".tmp").open("wb") as dst:
                while chunk := src.read(1024 * 1024):
                    dst.write(chunk)
        if sha(database.with_suffix(".tmp")) != DB_SHA:
            raise ValueError("SQLite archive member integrity failure")
        os.replace(database.with_suffix(".tmp"), database)
    return database


def freeze(database):
    database = Path(database)
    if sha(database) != DB_SHA:
        raise ValueError("This extraction is pinned to the documented SQLite release")
    db = sqlite3.connect(f"file:{database.as_posix()}?mode=ro", uri=True)
    db.row_factory = sqlite3.Row
    rows = [dict(r) for r in db.execute(SELECTION)]
    ids = sorted({r["STATION_NUMBER"] for r in rows})
    stations = [
        dict(r)
        for r in db.execute("SELECT * FROM STATIONS ORDER BY STATION_NUMBER")
        if r["STATION_NUMBER"] in ids
    ]
    data = ROOT / "data"
    data.mkdir(exist_ok=True)
    files = []
    for year in range(2020, 2025):
        subset = [r for r in rows if r["YEAR"] == year]
        raw = b"".join(encoded(r) for r in subset)
        target = data / f"monthly-{year}.jsonl.gz"
        # No filename or wall-clock timestamp in gzip headers.
        compressed = bytearray(gzip.compress(raw, compresslevel=9, mtime=0))
        compressed[9] = 255  # Stable gzip OS byte across Python 3.10–3.13.
        temporary = target.with_suffix(target.suffix + ".tmp")
        temporary.write_bytes(compressed)
        os.replace(temporary, target)
        files.append(
            {
                "path": target.relative_to(ROOT).as_posix(),
                "sha256": sha(target),
                "uncompressed_sha256": hashlib.sha256(raw).hexdigest(),
                "monthly_rows": len(subset),
                "calendar_days": sum(calendar.monthrange(year, r["MONTH"])[1] for r in subset),
            }
        )
    save_json(data / "stations.json", stations)
    save_json(
        data / "symbols.json",
        [dict(r) for r in db.execute("SELECT * FROM DATA_SYMBOLS ORDER BY SYMBOL_ID")],
    )
    save_json(
        data / "manifest.json",
        {
            "release": "2026-10-19",
            "retrieved_at_utc": "2026-11-29T05:16:52Z",
            "source_url": URL,
            "archive_bytes": 279999388,
            "archive_sha256": ZIP_SHA,
            "sqlite_bytes": database.stat().st_size,
            "sqlite_sha256": DB_SHA,
            "http_last_modified": "Thu, 29 Oct 2026 11:49:11 GMT",
            "http_etag": '"10b0739c-65ef9449c766a"',
            "sqlite_version": [dict(r) for r in db.execute("SELECT * FROM VERSION")],
            "selection_sql": SELECTION,
            "station_count": len(ids),
            "monthly_rows": len(rows),
            "station_sha256": sha(data / "stations.json"),
            "symbols_sha256": sha(data / "symbols.json"),
            "files": files,
            "licence": "Open Government Licence – Canada",
            "licence_url": "https://open.canada.ca/en/open-government-licence-canada",
            "catalogue_url": "https://open.canada.ca/data/en/dataset/1ee9e14d-0814-5201-a3be-705809d8ee0e",
            "attribution": "Contains information licensed under the Open Government Licence – Canada.",
        },
    )
    db.close()


def verify():
    manifest = json.loads((ROOT / "data/manifest.json").read_text(encoding="utf-8"))
    for name, key in [
        ("stations.json", "station_sha256"),
        ("symbols.json", "symbols_sha256"),
    ]:
        if sha(ROOT / "data" / name) != manifest[key]:
            raise ValueError(f"Source integrity failure: {name}")
    result = []
    for item in manifest["files"]:
        path = ROOT / item["path"]
        # Read once, verify and parse the same bytes (no hash/read race).
        compressed = path.read_bytes()
        raw = gzip.decompress(compressed)
        if (
            hashlib.sha256(compressed).hexdigest() != item["sha256"]
            or hashlib.sha256(raw).hexdigest() != item["uncompressed_sha256"]
        ):
            raise ValueError(f"Source integrity failure: {path.name}")
        rows = [json.loads(line) for line in raw.splitlines()]
        if len(rows) != item["monthly_rows"]:
            raise ValueError("Frozen row count changed")
        result.extend(rows)
    if len(result) != manifest["monthly_rows"]:
        raise ValueError("Manifest total changed")
    return manifest, result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["rehydrate", "freeze", "verify"])
    args = parser.parse_args()
    if args.command == "rehydrate":
        print(rehydrate())
    elif args.command == "freeze":
        freeze(ROOT / ".cache/hydat/Hydat.sqlite3")
    else:
        manifest, rows = verify()
        print(
            f"Verified {len(rows):,} original monthly rows / {manifest['station_count']} stations"
        )
