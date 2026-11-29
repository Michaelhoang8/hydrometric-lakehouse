# Data provenance and measurement contract

**Publisher:** Environment and Climate Change Canada, National Hydrological Service. [Historical Hydrometric Data catalogue](https://open.canada.ca/data/en/dataset/1ee9e14d-0814-5201-a3be-705809d8ee0e), [official downloads](https://collaboration.cmc.ec.gc.ca/cmc/hydrometrics/www/), [publisher overview](https://www.canada.ca/en/environment-climate-change/services/water-overview/quantity/national-hydrological-service/data-tools.html).

Contains information licensed under the [Open Government Licence – Canada](https://open.canada.ca/en/open-government-licence-canada). `publisher-catalogue.json` preserves the official catalogue's licence identifier and URL. The project is independent and is not endorsed by the publisher or the employer whose posting motivated it.

## Exact release

| Artifact | Bytes | SHA-256 |
|---|---:|---|
| `Hydat_sqlite3_20261019.zip` | 279,999,388 | `644d0b262963a0dd48ac25cd960d3194f02d993eed9aba8cf84f99523c602ed4` |
| `Hydat.sqlite3` | 1,302,107,136 | `a2c84de258187fb91645beea56b954c4b7bd363786660c21bf48b78cb7ec315a` |

Exact URL: `https://collaboration.cmc.ec.gc.ca/cmc/hydrometrics/www/Hydat_sqlite3_20261019.zip`. Retrieved 29 November 2026 at 05:16:52 UTC. The response reported Last-Modified `Thu, 29 Oct 2026 11:49:11 GMT` and ETag `"10b0739c-65ef9449c766a"`. SQLite `VERSION` records release date `2026-10-19 07:27:03.999`; this is publisher metadata, not an observation time or a timezone assertion.

The full ZIP and SQLite database stay in ignored `.cache`. `python -m lakehouse.source rehydrate` downloads the exact archive and verifies both hashes before accepting it. If the publisher removes or replaces this vintage, rehydration fails closed; the committed frozen extracts remain usable offline. `python -m lakehouse.source freeze` reconstructs the extracts from that verified SQLite file. The manifest records compressed and uncompressed SHA-256 hashes, original row counts, selection SQL, station and symbol hashes.

## Selection and grain

```sql
SELECT f.*
FROM DLY_FLOWS f JOIN STATIONS s USING (STATION_NUMBER)
WHERE s.PROV_TERR_STATE_LOC = 'AB'
  AND f.YEAR BETWEEN 2020 AND 2024
ORDER BY f.STATION_NUMBER, f.YEAR, f.MONTH;
```

This selects **all** matching flow records, not high-flow stations or an outcome-dependent sample: 18,321 original station-month rows across 390 stations. Each compressed JSONL shard retains every original `DLY_FLOWS` column and the SQLite numeric values. Station records and symbol definitions come from the same release. Python JSON round-trip preserves the binary floating-point values; no decimal precision is invented by rounding the extracts.

`DLY_FLOWS` stores day columns `FLOW1`–`FLOW31` and their symbols. Spark unpivots only valid calendar days, retaining nulls. All 18,321 `NO_DAYS` values equal the month's calendar length; **NO_DAYS is not the number of observed flows**. Invalid calendar slots in the original source contain neither a value nor a symbol. Leap day is retained in 2020 and 2024. The daily table's unique grain is `(station_id, observed_date)`; dates remain dates with no timestamp conversion.

| Quantity | Count |
|---|---:|
| Daily slots within source months | 558,650 |
| Non-null daily mean flows | 538,300 |
| Null daily flows | 20,350 |
| Negative readings, retained unchanged | 6 |
| Five-year station-calendar denominator | 712,530 |
| Days outside any selected source month | 153,880 |

The fixed 712,530 denominator is 390 stations × 1,827 calendar days. It describes this selected historical cohort, **not expected station operation or uptime**. Seasonal operation, station commissioning and discontinuation are not inferred. A missing source month differs from a null day inside a source month; the interface distinguishes both.

## Values and flags

Discharge is daily mean flow in m³/s. Symbols retained in this cohort are `A` (Partial Day), `B` (Ice Conditions), and `E` (Estimated). The source lookup also defines `D` and `S`, which the contract recognizes. A missing symbol means the source supplied no symbol; it is not proof of measurement accuracy. Negative flow is not automatically invalid, and all six source values survive unchanged. The project does not infer their physical cause.

Derived monthly means use **non-null daily values only**, with the observed count shown. They may exist for partial months where the publisher's own `MONTHLY_MEAN` is null; they are explicitly derived means, not replacements for publisher summaries. There is no mean-of-monthly-means shortcut, missing-as-zero fill, interpolation, cross-station flow sum, or river-volume claim.

## Authentic data versus fixtures

The source contains one historical release. It does not demonstrate real publisher revisions arriving over time. Source batches divide the same release into 12 calendar-month batches for 2020 and one annual batch for each later year. Controlled tests separately introduce duplicate input, overlapping keys, interrupted publication, a stale branch, and a single +1 m³/s correction. The correction is labelled `CONTROLLED TEST FIXTURE`, published to exercise time travel, then rolled back before final reporting. The final full output is compared at every original value, date, symbol and row hash with an independent Python expansion.
