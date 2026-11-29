"""Execute ingestion, controlled failure experiments, evolution and conservation."""

import copy
from datetime import datetime, timezone
import json
import platform
import time
import uuid

from pyspark.sql import functions as F

from . import engine
from .contracts import validate_months
from .reference import reconcile, verify_monthly
from .source import ROOT, save_json, sha, verify


def files(spark):
    return [
        row.asDict(recursive=True)
        for row in spark.sql(
            f"SELECT spec_id, count(*) AS files, sum(record_count) AS records, sum(file_size_in_bytes) AS bytes FROM {engine.TABLE}.files GROUP BY spec_id ORDER BY spec_id"
        ).collect()
    ]


def must_reject(action, text):
    try:
        action()
    except (ValueError, RuntimeError) as error:
        if text not in str(error):
            raise AssertionError(f"Wrong failure: {error}") from error
        return str(error)
    raise AssertionError("Expected rejection did not happen")


def safe_identifiers(value):
    """Preserve Iceberg's signed 64-bit identifiers in JavaScript review clients."""
    if isinstance(value, dict):
        return {
            key: (str(item) if item is not None else None)
            if key.endswith("snapshot_id") or key == "parent_id"
            else safe_identifiers(item)
            for key, item in value.items()
        }
    if isinstance(value, list):
        return [safe_identifiers(item) for item in value]
    return value


def execute(small=False):
    manifest, rows = verify()
    validate_months(rows)
    if small:
        ids = sorted({r["STATION_NUMBER"] for r in rows})[:8]
        rows = [r for r in rows if r["STATION_NUMBER"] in ids]
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid.uuid4().hex[:6]
    work = ROOT / "runtime" / run_id
    output = work / "report"
    work.mkdir(parents=True)
    spark = engine.session(work / "warehouse")
    started = time.perf_counter()
    events, checks = [], []
    try:
        with engine.writer_lock(work / "writer.lock"):
            engine.initialize(spark)
            bootstrap = engine.head(spark)
            assert spark.table(engine.TABLE).count() == 0
            checks.append({"name": "empty bootstrap snapshot", "passed": True})
            batches = [
                (
                    f"2020-{m:02d}",
                    [r for r in rows if r["YEAR"] == 2020 and r["MONTH"] == m],
                )
                for m in range(1, 13)
            ]
            batches += [
                (str(year), [r for r in rows if r["YEAR"] == year]) for year in range(2021, 2025)
            ]
            batches = [(key, value) for key, value in batches if value]
            first_key, first_rows = batches[0]
            before = engine.head(spark)
            message = must_reject(
                lambda: engine.ingest(spark, first_rows, first_key, fail_at="after_stage"),
                "Injected process failure",
            )
            assert engine.head(spark) == before and spark.table(engine.TABLE).count() == 0
            checks.append(
                {
                    "name": "failure after stage leaves main unchanged",
                    "passed": True,
                    "detail": message,
                }
            )
            first = engine.ingest(spark, first_rows, first_key)
            events.append(first)
            reader = (
                spark.read.format("iceberg")
                .option("snapshot-id", str(first["snapshot_id"]))
                .load(engine.TABLE)
            )
            reader_count = reader.count()
            replay = engine.ingest(spark, first_rows, first_key)
            assert replay["status"] == "replay" and engine.head(spark) == first["snapshot_id"]
            checks.append({"name": "recovered staged batch and idempotent replay", "passed": True})
            conflict = copy.deepcopy(first_rows)
            conflict[0]["FLOW1"] = 9999.0
            must_reject(lambda: engine.ingest(spark, conflict, first_key), "different content")
            checks.append({"name": "same batch id rejects changed bytes", "passed": True})
            # The schema is table-wide, not branch-local. Rename preserves field ID.
            old_id = engine.java_table(spark).schema().findField("symbol").fieldId()
            spark.sql(f"ALTER TABLE {engine.TABLE} RENAME COLUMN symbol TO quality_symbol")
            spark.sql(f"ALTER TABLE {engine.TABLE} ADD COLUMN review_note STRING")
            new_id = engine.java_table(spark).schema().findField("quality_symbol").fieldId()
            assert (
                old_id == new_id
                and spark.table(engine.TABLE).where("review_note IS NOT NULL").count() == 0
            )
            checks.append(
                {
                    "name": "rename preserves field id; added field reads null from old files",
                    "passed": True,
                    "field_id": old_id,
                }
            )
            for index, (key, batch) in enumerate(batches[1:], 1):
                if key == "2023":
                    before_files = files(spark)
                    spark.sql(
                        f"ALTER TABLE {engine.TABLE} ADD PARTITION FIELD bucket(8, station_id)"
                    )
                    checks.append(
                        {
                            "name": "partition evolution preserves existing files",
                            "passed": files(spark) == before_files,
                        }
                    )
                if index == 1:
                    must_reject(
                        lambda: engine.ingest(spark, batch, key, fail_at="after_publish"),
                        "after publication",
                    )
                    recovered = engine.ingest(spark, batch, key)
                    assert recovered["status"] == "replay"
                    events.append(
                        {
                            **recovered,
                            "status": "published-before-acknowledgment",
                            "total_daily_rows": spark.table(engine.TABLE).count(),
                        }
                    )
                    checks.append(
                        {
                            "name": "publication before acknowledgment recovers without duplicate rows",
                            "passed": True,
                        }
                    )
                else:
                    events.append(engine.ingest(spark, batch, key))
                print("BATCH", key, events[-1], flush=True)
            assert reader.count() == reader_count
            checks.append(
                {
                    "name": "pinned snapshot reader remains stable across later publications",
                    "passed": True,
                    "rows": reader_count,
                }
            )
            valid_head = engine.head(spark)
            must_reject(
                lambda: engine.ingest(spark, first_rows, "overlap-fixture"),
                "Duplicate daily grain",
            )
            assert engine.head(spark) == valid_head
            checks.append(
                {
                    "name": "overlapping daily keys rejected on isolated branch",
                    "passed": True,
                }
            )
            duplicate = first_rows + [first_rows[0]]
            must_reject(
                lambda: engine.ingest(spark, duplicate, "duplicate-fixture"),
                "Duplicate source",
            )
            checks.append(
                {
                    "name": "duplicate monthly source keys rejected before write",
                    "passed": True,
                }
            )
            # A deliberately stale branch must not overwrite a divergent main.
            spark.sql(
                f"ALTER TABLE {engine.TABLE} CREATE BRANCH stale_fixture AS OF VERSION {bootstrap}"
            )
            stale_rejected = False
            try:
                spark.sql(
                    "CALL lake.system.fast_forward('hydat.daily_flow','main','stale_fixture')"
                ).collect()
            except Exception as error:
                stale_rejected = "ancestor" in str(error).lower()
            assert stale_rejected and engine.head(spark) == valid_head
            checks.append(
                {
                    "name": "Iceberg fast-forward rejects divergent stale branch",
                    "passed": True,
                }
            )
            # Genuine Iceberg UPDATE on an explicitly labelled fixture branch.
            sample = (
                spark.table(engine.TABLE)
                .where("discharge_m3s IS NOT NULL")
                .orderBy("station_id", "observed_date")
                .first()
            )
            spark.sql(
                f"ALTER TABLE {engine.TABLE} CREATE BRANCH correction_fixture AS OF VERSION {valid_head}"
            )
            predicate = (
                f"station_id='{sample.station_id}' AND observed_date=DATE '{sample.observed_date}'"
            )
            spark.sql(
                f"UPDATE {engine.TABLE}.branch_correction_fixture SET discharge_m3s=discharge_m3s+1.0, review_note='CONTROLLED TEST FIXTURE' WHERE {predicate}"
            )
            fixture_head = engine.java_table(spark).refs().get("correction_fixture").snapshotId()
            spark.sql(
                "CALL lake.system.fast_forward('hydat.daily_flow','main','correction_fixture')"
            ).collect()
            changed = spark.table(engine.TABLE).where(predicate).first()
            assert changed.discharge_m3s == sample.discharge_m3s + 1.0
            historical = (
                spark.read.format("iceberg")
                .option("snapshot-id", str(valid_head))
                .load(engine.TABLE)
                .where(predicate)
                .first()
            )
            assert historical.discharge_m3s == sample.discharge_m3s
            spark.sql(
                f"CALL lake.system.rollback_to_snapshot('hydat.daily_flow', {valid_head})"
            ).collect()
            assert engine.head(spark) == valid_head
            assert spark.table(engine.TABLE).where("review_note IS NOT NULL").count() == 0
            checks.append(
                {
                    "name": "controlled correction, time travel and rollback",
                    "passed": True,
                    "fixture_snapshot_id": fixture_head,
                    "authentic_snapshot_id": valid_head,
                    "station_id": sample.station_id,
                    "date": str(sample.observed_date),
                    "authentic_value": sample.discharge_m3s,
                    "fixture_value": changed.discharge_m3s,
                }
            )
            layout_before = files(spark)
            result = spark.sql(r"""CALL lake.system.rewrite_data_files(table=>'hydat.daily_flow',
                where=>'observed_date < DATE \'2021-01-01\'',
                options=>map('min-input-files','2','target-file-size-bytes','134217728','output-spec-id','0'))""").collect()
            layout_after = files(spark)
            compact = {
                "before": layout_before,
                "after": layout_after,
                "procedure": [r.asDict() for r in result],
            }
            assert sum(x["files"] for x in layout_after) < sum(x["files"] for x in layout_before)
            checks.append(
                {
                    "name": "real small-file compaction reduces data files",
                    "passed": True,
                }
            )
            df = spark.table(engine.TABLE)
            csv_dir = work / "actual-daily-csv"
            df.orderBy("station_id", "observed_date").coalesce(1).write.option("header", True).csv(
                str(csv_dir)
            )
            csv_file = next(csv_dir.glob("part-*.csv"))
            actual, reference_months = reconcile(rows, csv_file, output)
            checks.append(
                {
                    "name": "all final daily values and lineage match independent Python expansion",
                    "passed": True,
                    **actual,
                }
            )
            monthly_df = df.groupBy(
                "station_id", F.date_format("observed_date", "yyyy-MM").alias("month")
            ).agg(
                F.count("*").alias("calendar_slots"),
                F.count("discharge_m3s").alias("observed"),
                F.avg("discharge_m3s").alias("mean_m3s"),
                F.min("discharge_m3s").alias("minimum_m3s"),
                F.max("discharge_m3s").alias("maximum_m3s"),
                F.sum(F.when(F.col("quality_symbol").isNotNull(), 1).otherwise(0)).alias("flagged"),
            )
            monthly = [r.asDict() for r in monthly_df.orderBy("station_id", "month").collect()]
            checks.append(
                {
                    "name": "observed-day monthly means reconcile independently",
                    "passed": True,
                    **verify_monthly(reference_months, monthly),
                }
            )
            planned = engine.planned_files(spark, "05BH004", "2023-01-01", "2024-01-01")
            planned["all_current_files"] = sum(x["files"] for x in layout_after)
            planned["predicate"] = (
                "station_id = '05BH004' AND observed_date >= '2023-01-01' AND observed_date < '2024-01-01'"
            )
            snapshots = []
            for row in spark.sql(
                f"SELECT snapshot_id,parent_id,operation,summary FROM {engine.TABLE}.snapshots ORDER BY committed_at"
            ).collect():
                snapshots.append(row.asDict(recursive=True))
            schema = engine.java_table(spark).schema().toString()
            report = {
                "run_id": run_id,
                "completed_at_utc": datetime.now(timezone.utc).isoformat(),
                "scope": "small-real-source-ci" if small else "all-Alberta-flow-stations-2020-2024",
                "elapsed_seconds": round(time.perf_counter() - started, 3),
                "spark_version": spark.version,
                "iceberg_version": "1.10.0",
                "python_version": platform.python_version(),
                "cpu_limit": 2,
                "driver_heap": "1536m",
                "container_memory_limit": "4g",
                "network_during_execution": "none",
                "source_manifest_sha256": sha(ROOT / "data/manifest.json"),
                "station_count": len({r["STATION_NUMBER"] for r in rows}),
                "monthly_source_rows": len(rows),
                "counts": actual,
                "checks": checks,
                "batches": events,
                "compaction": compact,
                "snapshots": snapshots,
                "final_snapshot_id": engine.head(spark),
                "pruning": planned,
                "schema": schema,
                "limits": [
                    "Single historical source release; corrections and failures are controlled fixtures.",
                    "Coverage counts calendar slots, not station uptime.",
                    "No forecasting, flood risk, or province-wide summed flow.",
                ],
            }
            if not all(c["passed"] for c in checks):
                raise AssertionError("At least one verification failed")
            save_json(output / "run.json", safe_identifiers(report))
            save_json(output / "monthly.json", monthly)
            stations = json.loads((ROOT / "data/stations.json").read_text(encoding="utf-8"))
            save_json(
                output / "stations.json",
                [s for s in stations if s["STATION_NUMBER"] in {r["STATION_NUMBER"] for r in rows}],
            )
            print(
                "VERIFIED",
                json.dumps(actual),
                "checks",
                len(checks),
                "output",
                output,
                flush=True,
            )
            # A bundle is published only after all checks pass; the report root is
            # selected by one atomic pointer, so interrupted exports stay invisible.
            if not small:
                import shutil

                destination = ROOT / "reports" / "bundles" / run_id
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copytree(output, destination)
                inventory = {
                    p.relative_to(destination).as_posix(): sha(p)
                    for p in sorted(destination.rglob("*"))
                    if p.is_file()
                }
                save_json(destination / "inventory.json", inventory)
                save_json(
                    ROOT / "reports/current.json",
                    {
                        "bundle": run_id,
                        "inventory_sha256": sha(destination / "inventory.json"),
                    },
                )
    finally:
        spark.stop()
