"""Run the checks and pack the findings, with the page, into one file: python -m waterlab.build"""

import base64
import json
from pathlib import Path

from . import lab

HERE = Path(__file__).parent


def results() -> dict:
    db = lab.load(lab.read())
    found = lab.flags(db)
    one = lambda q, *a: db.execute(q, a).fetchone()[0]  # noqa: E731
    metals = []
    for name, limit in lab.GUIDELINES.items():
        rows = db.execute("SELECT id, found, amount, limit_amount FROM result WHERE kind = 'routine' AND substance = ? AND found IS NOT NULL", (name,)).fetchall()
        points = [[1, r["amount"]] if r["found"] else [2 if r["id"] in found["blind"] else 0, r["limit_amount"]] for r in rows]
        points = [p for p in points if p[1]]  # a zero, or a limit nobody wrote down, cannot be drawn
        hidden = [r for r in rows if not r["found"]]
        metals.append({
            "name": name, "guideline": limit, "points": points, "tests": len(rows), "missed": len(hidden),
            "over": sum(1 for r in rows if r["found"] and (r["amount"] or 0) > limit), "blind": sum(1 for r in hidden if r["id"] in found["blind"]),
        })  # fmt: skip
    examples = {}
    for name, ids in found.items():
        # Spread the examples over different places and substances instead of taking the first few.
        seen, pick = set(), []
        for i in sorted(ids):
            r = db.execute("SELECT * FROM result WHERE id = ?", (i,)).fetchone()
            key = (r["substance"], r["org"])
            if key not in seen and len(pick) < 6:
                seen.add(key)
                shown = f"{r['value']} {r['unit']}".strip() if r["found"] else f"Not detected (limit {r['limit_value']} {r['limit_unit']})"
                pick.append([r["taken"], r["substance"], shown, ids[i]])
        examples[name] = pick
    pairs = {}
    for r in db.execute("SELECT substance, gap FROM pair"):
        pairs.setdefault(r["substance"], []).append(round(r["gap"], 1))
    pairs = sorted(([k, sorted(v)] for k, v in pairs.items() if len(v) >= 25), key=lambda x: x[1][len(x[1]) // 2])
    return {
        "total": one("SELECT COUNT(*) FROM result"), "places": one("SELECT COUNT(DISTINCT place) FROM result"),
        "from": one("SELECT MIN(taken) FROM result"), "to": one("SELECT MAX(taken) FROM result"),
        "flagged": len(set().union(*found.values())), "counts": {k: len(v) for k, v in found.items()},
        "blanks": one("SELECT COUNT(*) FROM result WHERE kind = 'blank' AND found IS NOT NULL"),
        "dirty": one("SELECT COUNT(*) FROM result WHERE kind = 'blank' AND found = 1 AND amount > 0"),
        "metals": metals, "examples": examples, "pairs": pairs,
    }  # fmt: skip


def main() -> None:
    data = results()
    text = json.dumps(data, separators=(",", ":"))
    (HERE / "results.json").write_text(text + "\n", encoding="utf-8", newline="\n")
    font = {k: base64.b64encode((HERE / f"page/{k}.woff2").read_bytes()).decode() for k in ("title", "text")}
    page = (HERE / "page/source.html").read_text(encoding="utf-8").replace("@@TITLE@@", font["title"]).replace("@@TEXT@@", font["text"]).replace("@@DATA@@", text)
    (HERE / "index.html").write_text(page, encoding="utf-8", newline="\n")
    print(data["total"], data["flagged"], data["counts"], data["dirty"], data["blanks"], data["places"], data["from"], data["to"])


if __name__ == "__main__":
    main()
