# Hydrometric lakehouse

Rivers are measured every day, until the gauge breaks. This project fills in what’s missing, says how far to trust it, and keeps the records straight.

<p align="center"><img src="gaps/film.webp" alt="A crayon chart of the Bow River with two weeks missing. Someone draws the missing part in red, then the real river appears in blue" width="100%"></p>

**Download the repo and open [`gaps/index.html`](gaps/index.html) in a browser.** Nothing to install.

| Try this | What it does |
| --- | --- |
| **Finish the river** | Draw the missing weeks yourself, then see what the river really did. |
| **Don’t use the average** | Filling a two-week hole with the usual amount for the date is off by about 67% a day. A straight line is off by 18%, and copying a nearby river by 16%. |
| **A hole can swallow a flood** | Hide the two weeks around a year’s highest day and a straight line gives back 53% of the flood. The river next door gives back 84%. |
| **Fix one of yours** | Paste a column with blanks. It fills what’s safe, leaves the rest empty, and marks every guess. |

There’s more in here: [how far to trust a “100-year flood”](#once-in-100-years), [lab results that can’t be believed](#not-detected-does-not-mean-safe) and [five years of river records](#river-flow-records).

<details>
<summary>How it works, and its limits</summary>

- [`gaps/measure.mjs`](gaps/measure.mjs) hides 1 to 60 real days in 390 river gauges, 12,391 times, fills each hole four ways and checks every day against the real reading.
- [`gaps/fill.js`](gaps/fill.js) does the filling, for the study and for the page. It takes the nearby gauge that moves most like yours on the days outside the hole, stretches its shape to fit, and pins it to both ends. If nothing nearby matches well enough, it says no.
- `node gaps/measure.mjs` works it all out again and `node gaps/build.mjs` packs the page. `node --test gaps/*.test.mjs` runs the tests.
- The figures are for the middle river, so half did worse. Winter flow under ice is already an estimate and changes slowly, which flatters every method. For holes of up to 3 days a straight line was the best of the four.
- The records have 55 real holes in the middle of a season. They’re left as they are.
</details>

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

<p align="center"><img src="docs/screenshots/records.webp" alt="Five years of daily flow for the Bow River at Calgary, with a grid of how many days were measured each month" width="100%"></p>

Every river gauge in Alberta from 2020 to 2024: 390 gauges and 558,650 days, of which 20,350 are missing. You can look up any of them.

```text
python -m lakehouse.serve --port 8851
```

Then open http://127.0.0.1:8851. It needs Python 3.10 or newer and nothing else.

The records are loaded with **Apache Spark** into an **Apache Iceberg** table, one batch at a time. Each batch is checked on a side copy before anyone can see it. If the program is killed halfway, running it again picks up where it left off and nothing is counted twice. To run that part yourself, start Docker and use `python run.py verify` for eight gauges or `python run.py full` for all of them.

<details>
<summary>How it is checked, and its limits</summary>

- A second program that shares no code with Spark rebuilds all 558,650 days from the original files. Every value, blank and note has to match, and so do 18,321 monthly averages.
- `python run.py recovery` kills the program at three bad moments and checks the table after each one.
- 15 checks cover repeated batches, crashes, two writers at once, renamed columns, undoing a mistake, and packing 30 files into 19 without losing a day.
- It runs on one computer. It’s the real software, but not a real cluster, and I haven’t measured its speed.
- Many gauges are only run in summer, so an empty month usually isn’t a fault. Rivers flow into each other, so adding gauges together counts the same water twice.
</details>

## Where the data comes from

River flow: Environment and Climate Change Canada, HYDAT database published October 19, 2026, from the [official download page](https://collaboration.cmc.ec.gc.ca/cmc/hydrometrics/www/). Contains information licensed under the [Open Government Licence – Canada](https://open.canada.ca/en/open-government-licence-canada). [`data/manifest.json`](data/manifest.json) has the exact files and fingerprints.

Code is MIT. The [other software and fonts](THIRD_PARTY_NOTICES.md) keep their own licences.
