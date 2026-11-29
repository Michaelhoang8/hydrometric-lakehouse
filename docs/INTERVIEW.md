# Interview walkthrough

## A conversational explanation

“I built a local Spark and Iceberg pipeline using Canada's historical hydrometric data. The source stores one month per row, with a separate column for every day's flow. I selected all Alberta flow stations over five years and transformed those into a daily table. The harder part was making publication reliable: a batch goes to an isolated branch, gets checked, and only then becomes visible. I tested retries, failures around publication, schema and partition changes, and rollback. A separate Python implementation compares every final reading with the source, and the interface lets someone inspect a station's coverage and the actual test evidence.”

## Details worth being able to explain

**Where did the data come from?** A downloaded official HYDAT SQLite ZIP from Environment and Climate Change Canada, not web scraping or synthetic generation. The exact archive and database hashes are recorded. The committed extracts preserve original rows from 390 Alberta stations, 2020–2024. There are 538,300 observed values and 20,350 null daily slots within 18,321 source months.

**What was a subtle data issue?** The monthly `NO_DAYS` field equals calendar length, not the number of observed readings. Treating it as observed coverage would overstate completeness. There are also six negative values and publisher flags; I preserved these rather than silently clamping or dropping them. Missing entire months remain distinct from null days inside a source month.

**Why Iceberg?** A directory of Parquet files alone does not establish which files belong to one accepted table state. Iceberg supplies atomic snapshots, historical reads and field identity. I used audit branches for data validation, then fast-forwarded main. I tested rename behavior using field IDs and added a new partition transform without rewriting earlier data.

**How is replay safe?** The batch hash is stored with the committed Iceberg snapshot. On retry, I walk the active snapshot ancestry. That avoids a separate success-ledger gap if the data commits but the process dies before recording success elsewhere. The same ID with changed bytes is rejected. History cannot be expired casually because replay depends on it.

**What exactly failed?** Controlled runs exit uncleanly after staged data exists and after publication but before acknowledgment. Fresh Spark processes must recover correctly. Other tests reject duplicate source rows, overlapping daily keys and a stale branch. A single-value correction is a labelled test fixture, and rollback restores the original value before the public report is exported.

**How did you check correctness independently?** Spark writes its actual final daily output. A Python calendar expansion computes an exact digest of all station/date/value/symbol/lineage rows without importing Spark code. It also checks monthly observed counts and means with `math.fsum`. The committed chart series are checked point-by-point against the source.

**What did compaction improve?** It reduced the actual number of small 2020 data files while preserving the complete logical output. I did not claim a query speedup, because I did not run a controlled performance benchmark. The displayed pruning statistic is a metadata scan plan's candidate-file count, not measured I/O.

**What would production require?** A managed catalogue and storage with documented concurrency guarantees, a scheduler, deployment and alerting, durable replay identity compatible with retention, authenticated access, a genuine publisher-release update policy, and operational tests beyond a local driver process. I have not deployed this to AWS or Databricks.

## Resume wording supported by this repository

“Built a reproducible Spark/Iceberg lakehouse from 18,321 official HYDAT monthly records, preserving 558,650 daily slots across 390 Alberta stations. Implemented branch validation, replay protection, schema and partition evolution, rollback and independent row-level reconciliation, with executable failure tests and a station-record review interface.”

Describe it as a personal portfolio project. Do not imply employment at Clio, production traffic, real publisher corrections, cloud experience that was not exercised, hydrological forecasting, or station uptime analysis.
