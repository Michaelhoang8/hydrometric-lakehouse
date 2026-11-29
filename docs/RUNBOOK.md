# Runbook

## Review without Spark

Use Python 3.10+ from the repository root:

```text
python -m lakehouse.source verify
python scripts/check_report.py
python -m lakehouse.serve --port 8851
```

Open `http://127.0.0.1:8851`. The server binds loopback and serves a fixed, verified report bundle. It has no mutation endpoints. Stop it with Ctrl+C.

## Execute the actual lakehouse

Docker Desktop must be running Linux containers, with at least 4 GiB available for this one container. The runner requires Linux/amd64 image support and an initially online dependency fetch. It never changes Docker engine settings or other containers.

```text
python run.py dependencies
python run.py verify
python run.py full
python run.py recovery
python scripts/check_report.py
```

`verify` executes the whole evolution/failure/conservation workflow against the first eight station IDs in the real frozen cohort; it writes an isolated report under `runtime` and does not replace the full public report. `full` uses all 390 stations and only publishes a new report pointer after all checks pass. `recovery` starts four separate Spark containers, with unclean exits at three commit boundaries, then checks recovery and local writer exclusion. Exit code 86 is expected for the three intentional crash phases. It retains its result at `reports/process-recovery.json`.

The runner uses a uniquely project-named container (`hydrometric-lakehouse-run`) with `--rm`, `--cpus=2`, `--memory=4g`, no network, and the repository mounted at `/workspace`. Do not run two copies of this runner simultaneously. Do not edit source while a run is executing. Each normal workflow uses a fresh runtime warehouse; it never destroys earlier snapshots. The official Apache image runs as root only inside this constrained local container to make the mounted output writable on Windows and Linux; this is not a hardened production image.

## Rebuild original extracts

```text
python -m lakehouse.source rehydrate
python -m lakehouse.source freeze
python -m lakehouse.source verify
```

This requires approximately 1.6 GB for the ignored source ZIP and SQLite file, plus runtime data. The full publisher database is never needed for normal offline tests or report review. Re-extraction from the documented release must reproduce all manifest content hashes. Do not accept a different release by changing its expected hash without documenting a new provenance and reconciliation run.

## Tests and browser evidence

```text
python -m unittest discover -s tests -v
python -m pip install -r requirements-dev.txt
python -m playwright install chromium
python scripts/browser_check.py
```

The browser script starts and stops its own loopback server, checks interactions and mobile overflow, and captures real screenshots and an automated recording. It does not launch the Spark pipeline. The CI workflow uses Ubuntu 24.04, pinned Playwright, the frozen full report check and the smaller actual Spark/Iceberg workflow. CI downloads runtime dependencies but does not fetch live HYDAT data.

## Recovery decisions

* **Different batch bytes:** stop. A batch ID cannot silently refer to revised source data. Prepare a separately versioned release and explicit replacement policy.
* **Staged branch with the same base/hash:** retry the batch. It revalidates the branch before publication.
* **Stale staged branch:** inspect its base and payload. Do not force main to it. Drop/recreate only after the intended new base and conflicts have been reviewed.
* **Failure after publication:** replay. The committed Iceberg snapshot identity prevents duplicate data.
* **Invalid input or overlapping daily grain:** accepted main remains unchanged. Inspect the isolated branch and source contract failure.
* **Damaged report:** the review server fails closed. Re-run the verified build or restore the accepted bundle; do not bypass hashes.
* **Compaction:** verify the complete logical output afterward. Do not equate fewer files with measured speedup.

No automatic snapshot expiration or orphan-file cleanup is provided. Retained snapshot ancestry is part of replay correctness. Runtime folders may be removed manually when no owned container is running and their evidence is no longer needed; they are not committed.
