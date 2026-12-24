import json
import unittest
from collections import defaultdict
from pathlib import Path

from waterlab import build, lab

GOOD = dict(
    org="O", sample="S", kind="Sample-Routine", place="P", taken="2024-05-01", depth="", substance="Cadmium", fraction="Total", form="", value="0.5",
    unit="ug/L", condition="", qualifier="", limit_kind="", limit_value="0.1", limit_unit="ug/L", method="200.8", lab="L", tested="2024-05-10",
)  # fmt: skip


def flagged(*rows):
    db = lab.load([GOOD | {"sample": str(i)} | r for i, r in enumerate(rows)])
    return {k: sorted(v) for k, v in lab.flags(db).items() if v}


class WaterLab(unittest.TestCase):
    def test_a_good_result_passes_every_check(self):
        self.assertEqual(flagged({}), {})

    def test_units_meet_in_the_middle(self):
        for text, unit in (
            ("0.0005", "mg/L"),
            ("0.5", "ug/l"),
            ("500", "ng/L"),
            ("0.0005", "mg/l as N"),
            ("500000", "pg/L"),
        ):
            self.assertEqual(lab.amount(text, unit), (0.5, "ug/L"))
        self.assertEqual(lab.amount("3.1", "NTU"), (3.1, "NTU"))
        self.assertIsNone(lab.amount("< 1.0", "mg/L")[0])

    def test_what_counts_as_detected(self):
        said = lambda c="", q="", v="1": lab.detected({"condition": c, "qualifier": q, "value": v})  # noqa: E731
        self.assertTrue(said())
        self.assertTrue(said("Present Above Quantification Limit", v=""))
        self.assertTrue(said("Detected Not Quantified", v=""))
        self.assertFalse(said("Not Detected", v=""))
        self.assertFalse(said("Present Below Quantification Limit", v=""))
        self.assertFalse(said(q="U"))
        self.assertIsNone(said("Not Reported", v=""))
        self.assertIsNone(said(v=""))

    def test_each_check_catches_its_own_fault_only(self):
        hidden = {"value": "", "condition": "Not Detected"}
        self.assertEqual(flagged(hidden | {"limit_value": "3"}), {"blind": [1]})
        self.assertEqual(flagged(hidden | {"limit_value": "0.72"}), {})
        blank = {"kind": "Quality Control Sample-Field Blank", "value": "0.2"}
        self.assertEqual(flagged({"value": "0.99"}, blank), {"blank": [1]})
        self.assertEqual(flagged({"value": "1.0"}, blank), {})
        self.assertEqual(flagged({"value": "0.99"}, blank | {"taken": "2024-05-02"}), {})
        twin = {"kind": "Quality Control Sample-Field Replicate"}
        self.assertEqual(flagged({"value": "1"}, twin | {"value": "1.3"}), {"twins": [1]})
        self.assertEqual(flagged({"value": "1"}, twin | {"value": "1.2"}), {})
        self.assertEqual(
            flagged({"value": "0.2"}, twin | {"value": "0.4"}), {}
        )  # too near the limit to judge
        self.assertEqual(
            flagged({"value": "1"}, {"value": "1.2", "fraction": "Dissolved"}), {"parts": [2]}
        )
        self.assertEqual(flagged({"tested": "1901-01-01"}), {"dates": [1]})
        self.assertEqual(flagged({"tested": "2024-10-28"}), {})
        self.assertEqual(flagged({"tested": "2024-10-29"}), {"late": [1]})
        self.assertEqual(flagged({"value": "0.05"}), {"exact": [1]})
        self.assertEqual(flagged({"value": "0.05", "qualifier": "J"}), {})
        self.assertEqual(flagged({"sample": "same"}, {"sample": "same"}), {"repeated": [2]})

    def test_a_method_can_allow_a_longer_wait(self):
        row = {"substance": "Mercury", "value": "0.3", "tested": "2024-07-15"}  # 75 days
        self.assertEqual(flagged(row | {"method": "245.1"}), {"late": [1]})
        self.assertEqual(flagged(row | {"method": "1631E"}), {})

    def test_the_real_file_against_a_separate_calculation(self):
        rows = lab.read()
        ids = {k: set(v) for k, v in lab.flags(lab.load(rows)).items()}
        blind, dates, seen, repeated = set(), set(), defaultdict(int), set()
        for i, r in enumerate(rows, 1):
            if r["tested"] and r["tested"] < r["taken"]:
                dates.add(i)
            key = tuple(v for k, v in r.items() if k != "lab")
            if seen[key]:
                repeated.add(i)
            seen[key] += 1
            limit = lab.GUIDELINES.get(r["substance"])
            if (
                limit
                and r["kind"].startswith("Sample")
                and any(w in r["condition"] for w in ("Not Detected", "Below"))
                and r["limit_value"]
            ):
                scale = (
                    1000
                    if r["limit_unit"].lower() == "mg/l"
                    else 0.001
                    if r["limit_unit"].lower() == "ng/l"
                    else 1
                )
                if float(r["limit_value"]) * scale > limit * (1 + 1e-9):
                    blind.add(i)
        self.assertEqual((blind, dates, repeated), (ids["blind"], ids["dates"], ids["repeated"]))
        self.assertEqual((len(rows), len(blind)), (44351, 180))

    def test_the_committed_page_is_current(self):
        here = Path(build.__file__).parent
        text = json.dumps(build.results(), separators=(",", ":"))
        self.assertEqual((here / "results.json").read_text(encoding="utf-8").strip(), text)
        self.assertIn(text, (here / "index.html").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
