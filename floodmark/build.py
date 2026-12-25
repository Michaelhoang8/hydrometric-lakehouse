"""Work out every estimate and pack the page into one file: python -m floodmark.build"""

import base64
import json
import random
from pathlib import Path

from . import flood

HERE = Path(__file__).parent
SHORTEST = 25  # years of record before an estimate is worth drawing
ROUNDS = 1000


def results(rounds: int = ROUNDS) -> dict:
    rivers, checks = [], {}
    for code, peaks in flood.read().items():
        order, rng, steps = sorted(peaks), random.Random(code), []
        for i in range(SHORTEST, len(order) + 1):
            flows = [peaks[y] for y in order[:i]]
            curve = flood.fit(flows)
            low, high = flood.band(flows, 100, rounds, rng)
            steps.append(
                [
                    order[i - 1],
                    *(round(flood.flow(curve, t), 1) for t in (10, 20, 50, 100)),
                    round(low, 1),
                    round(high, 1),
                ]
            )
        worst = max(order, key=lambda y: peaks[y])
        before = [peaks[y] for y in order if y < worst]
        odds = [
            round(flood.chance(flood.fit(record), peaks[worst]), 6)
            for record in (before, [*before, peaks[worst]])
        ]
        rivers.append(
            {
                "code": code,
                "name": flood.RIVERS[code],
                "peaks": [[y, peaks[y]] for y in order],
                "steps": steps,
                "worst": worst,
                "odds": odds,
            }
        )
    for years in (10, 20, 50):
        counts = [flood.lately(p, years) for p in flood.read().values()]
        checks[years] = {
            "beaten": sum(b for b, _ in counts),
            "tries": sum(n for _, n in counts),
            "each": [b for b, _ in counts],
        }
    return {"rivers": rivers, "checks": checks, "years": sum(len(r["peaks"]) for r in rivers)}


def page(text: str) -> str:
    font = {
        k: base64.b64encode((HERE / f"page/{k}.woff2").read_bytes()).decode()
        for k in ("title", "text")
    }
    source = (HERE / "page/source.html").read_text(encoding="utf-8")
    code = (HERE / "page/page.js").read_text(encoding="utf-8")
    return (
        source.replace("@@TITLE@@", font["title"])
        .replace("@@TEXT@@", font["text"])
        .replace("@@CODE@@", code)
        .replace("@@DATA@@", text)
    )


def main() -> None:
    data = results()
    text = json.dumps(data, separators=(",", ":"))
    (HERE / "results.json").write_text(text + "\n", encoding="utf-8", newline="\n")
    (HERE / "index.html").write_text(page(text), encoding="utf-8", newline="\n")
    for r in data["rivers"]:
        last = {s[0]: s for s in r["steps"]}
        print(
            r["name"],
            r["worst"],
            [round(1 / o) if o else "never" for o in r["odds"]],
            last.get(2012),
            last.get(2013),
            r["steps"][-1],
        )
    print(data["checks"], data["years"])


if __name__ == "__main__":
    main()
