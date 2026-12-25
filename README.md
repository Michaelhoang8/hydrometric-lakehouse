# Hydrometric lakehouse

Three tools for official water records. One shows how far to trust a “100-year flood”. One asks whether a lab result can be believed. The other builds a trustworthy history of river flow.

## Once in 100 years?

<p align="center"><img src="docs/screenshots/floodmark.webp" alt="A century of yearly floods on the Bow River in Calgary. The 2013 flood arrives, towers over the rest and pushes the 100-year line up. Then 100 houses, 26 of them flooded within 30 years" width="100%"></p>

Bridges, dikes and basements are built around the “100-year flood”. It’s an estimate, and a single year can move it. **Download the repo and open [`floodmark/index.html`](floodmark/index.html) in a browser**, then let 2013 happen to the Bow River. Nothing to install.

- **One year moved the line 22%.** From the records up to 2012, Calgary’s 100-year flood came out at 964 m³/s. Add 2013 and it’s 1,178. On the Elbow at Bragg Creek it rose 42%.
- **The flood looked almost impossible beforehand.** The method put the 2013 flood on the Bow at about once in 2,100 years the day before it came, and once in 420 the day after.
- **It isn’t a schedule.** Live 30 years at a 1-in-100 line and there’s a 26% chance of at least one flood.
- **Still, the lines mostly hold.** Standing in each of 444 later years across six rivers and using only the past, the 1-in-50 line was beaten 9 times. It should be 9.

<details>
<summary>How it works, and its limits</summary>

- [`floodmark/flood.py`](floodmark/flood.py) fits a generalized extreme value curve to each river’s yearly peaks using L-moments. The range around it comes from redrawing the record 1,000 times.
- `python -m floodmark.build` reruns everything in under a minute with only the Python standard library.
- The tests rebuild the moments from every pair and trio of years, solve the curve’s shape a second way, and compare 25 peaks with the daily records already in this repo.
- The range is meant to catch the true value 9 times in 10. On made-up rivers with 100 years of records it managed about 84%, so read it as slightly too narrow.
- Peaks are the highest daily average of each year. The top of a flood is higher. Dams change some of these rivers, and the method assumes the climate and the river stay the same. Rivers near each other flood together, so the 444 tries aren’t independent.
- Source: Water Survey of Canada, [Open Government Licence – Canada](https://open.canada.ca/en/open-government-licence-canada), 1908 to 2024. The older peaks came through the open [tidyhydat](https://github.com/ropensci/tidyhydat) test database and the station files in [ForecastFloodImpact](https://github.com/DaveCasson/ForecastFloodImpact). Use local flood maps for real decisions.
</details>

## “Not detected” does not mean safe

<p align="center"><img src="docs/screenshots/waterlab.webp" alt="Lab results for cadmium, lead and mercury, with the tests that were too weak to see harm marked in red" width="100%"></p>

A lab test can only see down to a certain amount. If that amount is higher than the level that can harm fish, a result of “not detected” tells you nothing. **Download the repo and open [`waterlab/index.html`](waterlab/index.html) in a browser.** Nothing to install.

It checks **44,351 real lab results** from 1,250 places in the United States, sent in by states, tribes and agencies.

- **132 of 293.** Cadmium was “not detected” 293 times. In 132 of those the test could not have seen a harmful amount.
- **Eight checks before anyone trusts a number.** Contaminated blanks, paired bottles that disagree, samples that sat too long, impossible dates, wrong totals, estimates written as facts, tests too weak to matter, and repeated lines. 3,627 results need a second look, and each says why.
- **How big is noise?** Two bottles of the same water agree within 2% for alkalinity, but differ by 18% in a typical ammonia pair.

<details>
<summary>How it works, and its limits</summary>

- [`waterlab/lab.py`](waterlab/lab.py) puts every value in the same unit and loads a relational database. Each check in [`checks.sql`](waterlab/checks.sql) is one readable SQL view.
- `python -m waterlab.build` reruns everything in about a second, with only the Python standard library. The tests plant one known fault per check and compare three checks with a separate calculation.
- Source: the EPA's [EPATADA](https://github.com/USEPA/EPATADA) package (CC0), from the Water Quality Portal. These are example files, not a survey of any river.
- Guidelines are the EPA's long-term criteria for aquatic life. Cadmium, lead, nickel and zinc are at a hardness of 100 mg/L, and most metals criteria apply to the dissolved part. Treat a flag as “look again”, not “wrong”. The EPA does not endorse this project.
</details>

## River flow records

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

## Design and licensing

[Architecture](docs/ARCHITECTURE.md) · [Measurement contract](docs/PROVENANCE.md) · [Runbook](docs/RUNBOOK.md)

Code is MIT-licensed. Government data and third-party runtimes retain their own [licences and notices](THIRD_PARTY_NOTICES.md).
