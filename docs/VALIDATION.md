# Executed validation

Local execution completed on **29 November 2026**. These results describe executed local checks; they are not a claim that GitHub CI has already run. The repository workflow executes the smaller real-data lifecycle and the other checks after publication.

| Check | Executed result |
|---|---|
| Original source extraction | Exact pinned ZIP and SQLite hashes; re-extraction reproduced all frozen content hashes |
| Python source/report/HTTP suite | 19 tests passed |
| Full actual Spark/Iceberg workflow | 15 checks passed; 390 stations, 18,321 original months, 558,650 daily rows |
| Smaller actual Spark/Iceberg workflow | 15 checks passed; first 8 station IDs, 12,186 daily rows |
| Independent full daily reconciliation | Every date, exact float value, null, symbol and source-row hash matched |
| Independent aggregate reconciliation | 18,321 station-months; maximum mean difference 1.7763568394002505e-15 m³/s |
| Public report series | All 558,650 displayed station-day points matched the original source |
| Fresh-process recovery | Four separate Spark containers; three unclean exit boundaries; 60 final daily rows; replay and matching staging-ref cleanup passed |
| Local writer exclusion | A separate OS process was unable to acquire the held warehouse lock |
| Browser verification | 26 Chromium checks passed; desktop and mobile; no JavaScript errors or horizontal page overflow |
| Media | 7 actual screenshots; 13.40-second automated recording of the running interface |
| Static checks | Ruff checks and formatting passed |

The full canonical daily-row SHA-256 is `940b9d0c5bd0db12ea1ce188d305dfa175cb4e900b9d841152cac974194ecee8`. The smaller cohort's digest is `7c151128b6322ade256f8d46dc696fac082fca12adf8134f1baf350a983c8688`. Snapshot IDs, file paths and wall-clock durations vary across runs; source selection and logical values do not.

The full workflow's active file count fell from 30 to 19 after 12 small 2020 files became one compacted file. A fixed Bow River at Calgary / 2023 predicate planned one candidate file out of 19. No latency benchmark, measured I/O saving or distributed throughput claim is made.

## Retained evidence

* `reports/current.json` selects the immutable full report bundle and its hashed inventory.
* The bundle's `run.json` records actual versions, resource bounds, source-manifest hash, batch snapshots, field-ID preservation, controlled-correction values, compaction results and checks.
* `reports/small-run.json` retains the smaller real-source workflow result.
* `reports/process-recovery.json` records three intentional unclean driver-process exits and fresh-process recovery. This is not a host power-loss experiment.
* `reports/browser-checks.json` records the actual interaction checks.
* `reports/final-validation.json` records evidence hashes and media inspection.

The browser recording is automated: it selects a year, inspects a daily reading, switches to a station with gaps, opens the snapshot results and shows source/method documentation. Screenshots show real report data. They are not static UI previews or a claim of manually operating a government system.

## Known boundaries

One historical release is used. Source batches are deliberate slices of that release, not publisher arrivals. Changed-data, failure and schema-evolution experiments are labelled fixtures. The final published measurement report contains no corrected fixture values. Runs use a local two-core Spark driver and Hadoop catalogue on a local filesystem; there is no cloud deployment, multi-node test, scheduler, production SLA or forecast.

The pipeline checks conservation and measurement semantics, not the scientific accuracy of the publisher's readings. Complete calendar coverage does not establish station uptime, and missing calendar months are not classified as outages.
