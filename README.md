# Hydrometric lakehouse

A reproducible **Spark + Apache Iceberg** pipeline for official Canadian hydrometric records, with branch validation, recovery, schema evolution and a station-level review interface.

The frozen source contains **18,321 monthly rows from 390 Alberta stations, 2020–2024**. Spark expands them into **558,650 daily slots**, preserving **538,300 observations**, **20,350 nulls**, original quality flags and six negative readings. Every final daily value is checked against an independent Python expansion of the source.

![Bow River at Calgary daily flow and monthly coverage](docs/screenshots/bow-river-record.png)

## What runs

* **Actual Spark 3.5.7 and Iceberg 1.10.0:** a pinned Linux container, `local[2]`, 1536 MiB driver heap and no network during execution.
* **Branch-first publication:** validate counts, daily grain and values before advancing main. Batch hashes in the active snapshot ancestry make replay safe after a lost acknowledgment.
* **Real recovery:** four separate Spark processes exercise three unclean-exit boundaries: after branch creation, after staged append, and after publication. Matching leftover staging references are removed on replay.
* **Evolution and rollback:** preserve a renamed column's field ID, add a nullable field, change the partition specification for later writes, read historical snapshots, and roll back a labelled correction fixture.
* **Verified maintenance:** compaction reduces active files from **30 to 19**. Full row-level reconciliation proves the final logical output is unchanged. A fixed station/year predicate plans **1 of 19** files; this is a metadata planning result, not a measured speedup.
* **Reviewable evidence:** station search, year filters, a daily-flow inspector, quality flags, monthly coverage, tabular values, accepted-batch history and executed checks.

![Source gaps remain distinct from null values](docs/screenshots/source-gaps.png)

## Review locally

Python 3.10+ is sufficient to inspect the committed report; no database setup or Spark download is needed.

```text
python -m lakehouse.source verify
python scripts/check_report.py
python -m lakehouse.serve --port 8851
```

Open `http://127.0.0.1:8851`. The read-only server verifies the report inventory before serving it.

To execute the pipeline, start Docker with Linux/amd64 support:

```text
python run.py verify
python run.py full
python run.py recovery
```

`verify` uses eight genuine source stations and runs the complete lifecycle. `full` rebuilds all 390 stations and publishes a new report only after validation. Dependencies are downloaded by pinned digest/hash; the data-processing containers run without network access. The full publisher ZIP and SQLite file are optional, ignored and reproducibly rehydratable. See the [runbook](docs/RUNBOOK.md).

## Validation and evidence

The retained full run passed **15 pipeline checks**, exact daily-row reconciliation, and all **18,321** independent monthly mean/count comparisons. The largest monthly mean discrepancy was approximately **1.78 × 10⁻¹⁵ m³/s**. Tests cover calendar rules, non-finite data, duplicate keys, source flags, content-bound batch identity, corrupted report assets and actual HTTP serving. Separate process-recovery and browser results are retained under `reports/`.

![Actual batch publication and verification results](docs/screenshots/snapshot-review.png)

[Watch the recorded station and snapshot walkthrough](docs/recordings/station-and-snapshot-walkthrough.mp4). This is an automated recording of the running local interface, not a mockup or evidence of a manual production deployment.

```text
python -m unittest discover -s tests -v
python -m pip install -r requirements-dev.txt
python -m playwright install chromium
python scripts/browser_check.py
```

CI uses Ubuntu 24.04 and runs frozen-source/report checks, the actual smaller Spark/Iceberg workflow, fresh-process recovery, and browser interactions. Local validation is documented separately from GitHub CI status in [VALIDATION.md](docs/VALIDATION.md).

## Source and scope

Data is from Environment and Climate Change Canada's **HYDAT SQLite release dated 19 October 2026**, downloaded from the [official publisher directory](https://collaboration.cmc.ec.gc.ca/cmc/hydrometrics/www/). The [provenance record](docs/PROVENANCE.md) includes the exact URL, archive/database hashes, extraction SQL, original-grain details and licence. Contains information licensed under the [Open Government Licence – Canada](https://open.canada.ca/en/open-government-licence-canada).

Missing months differ from null days inside a source month. Coverage is descriptive, **not station uptime**. Monthly means use observed days only. Flags and negative values are retained. The project makes no flood forecast, water-safety, cross-station total-flow, or production-scale claim. It uses one authentic historical release; corrections and failure cases are explicitly controlled fixtures and are absent from the final displayed measurements.

## Job reference and design

Built around the responsibilities of [Clio's Data Engineer, Platform posting](https://www.clio.com/about/careers/job_posting-3-7382/), verified on 29 November 2026: batch pipelines, Spark, Python/SQL, data lakes, data integrity and accessible datasets. The posting covers Canada excluding Quebec, with twice-weekly office attendance for local Calgary/Burnaby/Toronto candidates. It requires experience but states no numeric years or junior level. This is an independent portfolio project, not employer work or a claim to meet every qualification.

[Job verification and mapping](docs/job-source.json) · [Architecture](docs/ARCHITECTURE.md) · [Measurement contract](docs/PROVENANCE.md) · [Runbook](docs/RUNBOOK.md) · [Interview guide](docs/INTERVIEW.md)

Code is MIT-licensed. Government data and third-party runtimes retain their own [licences and notices](THIRD_PARTY_NOTICES.md).
