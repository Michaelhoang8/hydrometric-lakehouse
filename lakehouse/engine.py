"""Real Spark transformations and Iceberg branch-first publication.

The cooperating writer lock is local/Linux. Iceberg supplies snapshot isolation;
this module does not claim a distributed scheduler or multi-table transactions.
"""

from contextlib import contextmanager
import fcntl
import hashlib
from pathlib import Path
import re

from pyspark.sql import SparkSession, functions as F, types as T

from .contracts import payload_hash, validate_months
from .source import encoded

TABLE = "lake.hydat.daily_flow"


def session(warehouse):
    spark = (
        SparkSession.builder.appName("hydrometric-lakehouse")
        .master("local[2]")
        .config(
            "spark.sql.extensions",
            "org.apache.iceberg.spark.extensions.IcebergSparkSessionExtensions",
        )
        .config("spark.sql.catalog.lake", "org.apache.iceberg.spark.SparkCatalog")
        .config("spark.sql.catalog.lake.type", "hadoop")
        .config("spark.sql.catalog.lake.warehouse", str(Path(warehouse).resolve()))
        .config("spark.sql.shuffle.partitions", "2")
        .config("spark.default.parallelism", "2")
        .config("spark.sql.session.timeZone", "UTC")
        .config("spark.ui.enabled", "false")
        .config("spark.sql.adaptive.enabled", "false")
        .config("spark.driver.maxResultSize", "256m")
        .getOrCreate()
    )
    spark.sparkContext.setLogLevel("ERROR")
    return spark


@contextmanager
def writer_lock(path):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a+") as stream:
        try:
            fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as error:
            raise RuntimeError("Another local writer owns this warehouse") from error
        try:
            yield
        finally:
            fcntl.flock(stream, fcntl.LOCK_UN)


def java_table(spark):
    return spark._jvm.org.apache.iceberg.spark.Spark3Util.loadIcebergTable(
        spark._jsparkSession, TABLE
    )


def head(spark):
    table = java_table(spark)
    table.refresh()
    current = table.currentSnapshot()
    return current.snapshotId() if current else None


def initialize(spark):
    spark.sql("CREATE NAMESPACE IF NOT EXISTS lake.hydat")
    spark.sql(f"""CREATE TABLE IF NOT EXISTS {TABLE} (
        station_id STRING NOT NULL, observed_date DATE NOT NULL,
        discharge_m3s DOUBLE, symbol STRING, source_row_sha256 STRING NOT NULL,
        batch_id STRING NOT NULL
    ) USING iceberg PARTITIONED BY (years(observed_date))
    TBLPROPERTIES ('format-version'='2', 'write.parquet.compression-codec'='zstd',
                  'write.target-file-size-bytes'='134217728')""")
    if head(spark) is None:
        java_table(spark).newAppend().set("ingest.bootstrap", "empty").commit()


def transform(spark, rows, batch_id):
    validate_months(rows)
    fields = [
        T.StructField("STATION_NUMBER", T.StringType(), False),
        T.StructField("YEAR", T.IntegerType(), False),
        T.StructField("MONTH", T.IntegerType(), False),
        T.StructField("source_row_sha256", T.StringType(), False),
    ]
    for day in range(1, 32):
        fields.extend(
            [
                T.StructField(f"FLOW{day}", T.DoubleType()),
                T.StructField(f"FLOW_SYMBOL{day}", T.StringType()),
            ]
        )
    records = []
    for row in rows:
        item = {f.name: row.get(f.name) for f in fields}
        item["source_row_sha256"] = hashlib.sha256(encoded(row)).hexdigest()
        for day in range(1, 32):
            if item[f"FLOW{day}"] is not None:
                item[f"FLOW{day}"] = float(item[f"FLOW{day}"])
        records.append(item)
    raw = spark.createDataFrame(records, T.StructType(fields))
    days = F.array(
        *[
            F.struct(
                F.lit(day).alias("day"),
                F.col(f"FLOW{day}").alias("value"),
                F.col(f"FLOW_SYMBOL{day}").alias("symbol"),
            )
            for day in range(1, 32)
        ]
    )
    daily = (
        raw.withColumn("start", F.make_date("YEAR", "MONTH", F.lit(1)))
        .withColumn("reading", F.explode(days))
        .where(F.col("reading.day") <= F.dayofmonth(F.last_day("start")))
        .select(
            F.col("STATION_NUMBER").alias("station_id"),
            F.date_add("start", F.col("reading.day") - 1).alias("observed_date"),
            F.col("reading.value").alias("discharge_m3s"),
            F.col("reading.symbol").alias("symbol"),
            "source_row_sha256",
        )
        .withColumn("batch_id", F.lit(batch_id))
    )
    columns = spark.table(TABLE).columns
    if "quality_symbol" in columns:
        daily = daily.withColumnRenamed("symbol", "quality_symbol")
    if "review_note" in columns:
        daily = daily.withColumn("review_note", F.lit(None).cast("string"))
    return daily.select(*columns)


def committed_batch(spark, batch_id, expected_hash):
    table = java_table(spark)
    current = table.currentSnapshot()
    while current is not None:
        summary = current.summary()
        if summary.get("ingest.batch_id") == batch_id:
            if summary.get("ingest.payload_sha256") != expected_hash:
                raise ValueError("Batch identifier reused with different content")
            return current.snapshotId()
        parent = current.parentId()
        current = table.snapshot(parent) if parent is not None else None
    return None


def validate_daily(df, expected_count):
    count = df.count()
    if count != expected_count:
        raise ValueError(f"Daily count mismatch: {count} != {expected_count}")
    if (
        df.where(
            "station_id IS NULL OR observed_date IS NULL OR source_row_sha256 IS NULL OR batch_id IS NULL"
        )
        .limit(1)
        .count()
    ):
        raise ValueError("Null required daily key or lineage")
    if df.groupBy("station_id", "observed_date").count().where("count > 1").limit(1).count():
        raise ValueError("Duplicate daily grain")
    if (
        df.where(F.isnan("discharge_m3s") | (F.abs("discharge_m3s") == float("inf")))
        .limit(1)
        .count()
    ):
        raise ValueError("Non-finite daily flow")
    return count


def ingest(spark, rows, batch_id, fail_at=None):
    """Caller holds writer_lock. A replay checks the active snapshot ancestry.

    fail_at is used only by explicitly labelled failure experiments.
    A post-publish crash is safe: batch identity lives in Iceberg, not a side ledger.
    """
    if not re.fullmatch(r"[a-z0-9_-]{1,70}", batch_id):
        raise ValueError("Invalid batch identifier")
    validate_months(rows)
    digest = payload_hash(rows)
    branch = "stage_" + hashlib.sha256(batch_id.encode()).hexdigest()[:16]
    existing = committed_batch(spark, batch_id, digest)
    if existing is not None:
        # A publication-before-acknowledgment crash can leave our staging ref.
        # Only remove the exact owned, matching committed snapshot.
        table = java_table(spark)
        reference = table.refs().get(branch)
        if reference is not None and reference.snapshotId() == existing:
            staged = table.snapshot(existing)
            if (
                staged.summary().get("ingest.batch_id") == batch_id
                and staged.summary().get("ingest.payload_sha256") == digest
            ):
                spark.sql(f"ALTER TABLE {TABLE} DROP BRANCH {branch}")
        return {
            "batch_id": batch_id,
            "status": "replay",
            "snapshot_id": existing,
            "sha256": digest,
        }
    base = head(spark)
    table = java_table(spark)
    reference = table.refs().get(branch)
    needs_write = reference is None or reference.snapshotId() == base
    if reference is not None and not needs_write:
        staged = table.snapshot(reference.snapshotId())
        if staged.summary().get("ingest.payload_sha256") != digest or str(
            staged.summary().get("ingest.base")
        ) != str(base):
            raise ValueError(
                "Stale or conflicting staged batch; inspect before dropping its branch"
            )
    if reference is None:
        spark.sql(f"ALTER TABLE {TABLE} CREATE BRANCH {branch} AS OF VERSION {base}")
    if fail_at == "after_branch":
        raise RuntimeError("Injected process failure after branch creation before append")
    if needs_write:
        df = transform(spark, rows, batch_id)
        (
            df.writeTo(f"{TABLE}.branch_{branch}")
            .option("snapshot-property.ingest.batch_id", batch_id)
            .option("snapshot-property.ingest.payload_sha256", digest)
            .option("snapshot-property.ingest.base", str(base))
            .append()
        )
    if fail_at == "after_stage":
        raise RuntimeError("Injected process failure after staged data commit")
    import calendar

    expected_added = sum(calendar.monthrange(r["YEAR"], r["MONTH"])[1] for r in rows)
    expected = (
        spark.read.format("iceberg").option("snapshot-id", str(base)).load(TABLE).count()
        + expected_added
    )
    validate_daily(spark.table(f"{TABLE}.branch_{branch}"), expected)
    if head(spark) != base:
        raise ValueError("Concurrent main advancement; rebase explicitly")
    spark.sql(f"CALL lake.system.fast_forward('hydat.daily_flow', 'main', '{branch}')").collect()
    current = head(spark)
    if fail_at == "after_publish":
        raise RuntimeError("Injected process failure after publication before acknowledgment")
    spark.sql(f"ALTER TABLE {TABLE} DROP BRANCH {branch}")
    return {
        "batch_id": batch_id,
        "status": "published",
        "base_snapshot_id": base,
        "snapshot_id": current,
        "sha256": digest,
        "daily_rows_added": expected_added,
        "total_daily_rows": expected,
    }


def planned_files(spark, station, start, end):
    expressions = spark._jvm.org.apache.iceberg.expressions.Expressions
    combine = getattr(expressions, "and")
    predicate = combine(
        expressions.equal("station_id", station),
        combine(
            expressions.greaterThanOrEqual("observed_date", start),
            expressions.lessThan("observed_date", end),
        ),
    )
    tasks = java_table(spark).newScan().filter(predicate).planFiles()
    count, size = 0, 0
    try:
        iterator = tasks.iterator()
        while iterator.hasNext():
            item = iterator.next().file()
            count += 1
            size += item.fileSizeInBytes()
    finally:
        tasks.close()
    return {
        "planned_files": count,
        "planned_file_bytes": size,
        "meaning": "Iceberg planFiles candidates; not measured bytes read",
    }
