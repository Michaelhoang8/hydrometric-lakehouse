# Architecture and decisions

```mermaid
flowchart LR
  A[Official HYDAT ZIP] --> B[Verified SQLite release]
  B --> C[Immutable monthly extracts + manifest]
  C --> D[Python source contracts]
  D --> E[Spark calendar unpivot]
  E --> F[Iceberg audit branch]
  F --> G[Count + grain + finite-value checks]
  G --> H[Atomic fast-forward of main]
  H --> I[Snapshot reads + monthly aggregation]
  I --> J[Independent Python reconciliation]
  J --> K[Verified report bundle]
  K --> L[Station + snapshot inspector]
```

## Why this stack

Clio's verified Data Engineer, Platform posting calls for Python/SQL, Spark, batch pipelines, data lakes, integrity checks and accessible analytical datasets. This project executes those responsibilities locally. Apache Iceberg makes schema identity, partition evolution, snapshots and publication boundaries testable. It is an open-source local lakehouse demonstration; AWS, Databricks, Kafka and Airflow are not claimed or stubbed.

The pinned official Apache Spark 3.5.7 Linux/amd64 image includes Java 11 and its Python runtime; `run.json` records the actual Python version. The Iceberg 1.10.0 Spark 3.5 / Scala 2.12 runtime JAR is pinned by SHA-256. Docker limits each run to two CPUs and 4 GiB; Spark uses `local[2]`, two shuffle partitions and a 1536 MiB driver heap. Container execution has `--network=none`. Dependency acquisition is a separate online step. This is distributed-engine execution in one local process, not a multi-node scalability benchmark.

## Publication contract

Each batch has a stable identifier and a content hash over sorted original monthly rows. The initial empty Iceberg snapshot provides a real base for the first audit branch. New data is written to a separate branch with the batch ID, payload hash and expected base snapshot in Iceberg snapshot properties. The complete branch must satisfy the expected row count, unique daily grain, required lineage and finite-value checks before `main` is advanced.

Replay examines **the current main snapshot's ancestry**, not a separately written success ledger. Thus a process that publishes and exits before acknowledgment is recognized on retry. Reusing a batch ID with different bytes fails. A completed staged retry can reuse the branch only when its hash and recorded base match. An owned branch that still points exactly at unchanged main has no appended data and may resume its append after a pre-append process death. Replay removes a leftover staging reference only when it points to the exact matching committed snapshot. Overlapping station-days cannot be accepted as a new append batch. This is an immutable source-release append protocol; it is not a general change-data-capture merge implementation.

A cooperating-writer Linux `flock` protects a warehouse during the orchestrated run. Iceberg additionally rejects a fast-forward from a branch whose history no longer extends main. The notebook-style fixture API is not a remote concurrent-writer service. The lock assumes a local filesystem with working advisory locks. It does not assert distributed consensus, multi-table transactions or host power-loss durability.

Failed staged writes remain inspectable as branches; they never enter the accepted main lineage. There is no automatic unsafe orphan deletion. Snapshots are retained because replay identity depends on ancestry. Expiring history requires a separate durable idempotency design and is deliberately outside this implementation.

## Evolution and maintenance

The actual table starts partitioned by `years(observed_date)`. Ingesting 2020 monthly creates small files. Before 2023, the partition specification adds `bucket(8, station_id)`; existing files retain their earlier specification. Queries and reconciliation span both. The compaction procedure rewrites the 2020 small files under spec 0 and records real before/after file counts. It is followed by full row-level conservation, not merely a count comparison.

The `symbol` field is renamed to `quality_symbol`; its Iceberg field ID must stay unchanged. Adding nullable `review_note` must return null for old files. **Schema is table-wide, not branch-local.** The schema change is a controlled engineering exercise, not a claimed publisher schema change. Time-travel tests deliberately read historical snapshots; they do not assume a branch gives independent schema isolation. See [Iceberg branching semantics](https://iceberg.apache.org/docs/1.10.0/branching/) and [maintenance procedures](https://iceberg.apache.org/docs/1.10.0/spark-procedures/).

File pruning evidence uses the actual Java Iceberg `newScan().filter(...).planFiles()` API. It reports candidate data files and their file sizes for a fixed station/year predicate. It does **not** report actual disk bytes read, query latency improvement, cache state or a benchmark speedup.

## Independent reconciliation and reports

`reference.py` imports no Spark/Iceberg code. It expands source months with Python's calendar library, hashes sorted station/date/value/symbol/source-row-hash records with exact `float.hex()` values, and compares that digest with the real Spark CSV export. It independently checks every station-month observed count and mean using `math.fsum`. `scripts/check_report.py` also compares every displayed series point with the frozen source and validates the report inventory.

A run builds reports in an isolated runtime directory. Only after all checks pass is the bundle copied to `reports/bundles/<run-id>`, hashed, and exposed by an atomic `reports/current.json` replacement. A partial bundle cannot replace the accepted pointer. The read-only server verifies and caches every referenced byte at startup; it refuses corrupted or unexpected files. This is integrity against accidental changes in a trusted local checkout, not signed provenance against an attacker who can rewrite code and manifests.

The UI renders actual exported station records and verification results. It performs no data repair, recomputation of monthly flow means, or invented timeline animation. Selection races are guarded so a slow station request cannot overwrite a later selection. Reduced motion, mobile layouts, a table alternative and explicit empty/error states are included.
