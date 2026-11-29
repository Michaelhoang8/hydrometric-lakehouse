import copy
import unittest

from lakehouse.contracts import payload_hash, validate_months
from lakehouse.reference import expected, verify_monthly
from lakehouse.source import verify


class SourceContracts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest, cls.rows = verify()
        cls.february = next(r for r in cls.rows if r["YEAR"] == 2020 and r["MONTH"] == 2)

    def test_full_frozen_source_and_station_grain(self):
        keys = validate_months(self.rows)
        self.assertEqual(len(keys), 18321)
        self.assertEqual(len({key[0] for key in keys}), 390)

    def test_daily_null_negative_and_symbol_conservation(self):
        counts, months = expected(self.rows)
        self.assertEqual(
            (
                counts["daily_rows"],
                counts["observed"],
                counts["missing"],
                counts["negative"],
            ),
            (558650, 538300, 20350, 6),
        )
        self.assertEqual(
            sum(counts[k] for k in counts if k.startswith("symbol_")),
            counts["daily_rows"],
        )
        self.assertEqual(len(months), 18321)

    def test_leap_day_survives(self):
        counts, _ = expected([self.february])
        self.assertEqual(counts["daily_rows"], 29)

    def test_impossible_calendar_value_rejected(self):
        row = copy.deepcopy(self.february)
        row["FLOW30"] = 1.0
        with self.assertRaisesRegex(ValueError, "non-existent"):
            validate_months([row])

    def test_unknown_symbol_rejected_even_when_flow_null(self):
        row = copy.deepcopy(self.february)
        row["FLOW1"], row["FLOW_SYMBOL1"] = None, "X"
        with self.assertRaisesRegex(ValueError, "Unknown"):
            validate_months([row])

    def test_nonfinite_and_bool_rejected(self):
        for value in [float("nan"), float("inf"), -float("inf"), True]:
            row = copy.deepcopy(self.february)
            row["FLOW1"] = value
            with self.subTest(value=value):
                with self.assertRaisesRegex(ValueError, "Non-finite"):
                    validate_months([row])

    def test_duplicate_months_fail_closed(self):
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            validate_months([self.february, self.february])

    def test_no_days_is_calendar_not_observed_denominator(self):
        row = copy.deepcopy(self.february)
        row["NO_DAYS"] = 28
        with self.assertRaisesRegex(ValueError, "calendar"):
            validate_months([row])

    def test_float_year_rejected(self):
        row = copy.deepcopy(self.february)
        row["YEAR"] = 2020.0
        with self.assertRaisesRegex(ValueError, "cohort"):
            validate_months([row])

    def test_batch_hash_order_invariant_content_sensitive(self):
        rows = copy.deepcopy(self.rows[:2])
        self.assertEqual(payload_hash(rows), payload_hash(list(reversed(rows))))
        rows[0]["FLOW1"] = 4321.0
        self.assertNotEqual(payload_hash(rows), payload_hash(self.rows[:2]))

    def test_empty_month_mean_is_not_zero(self):
        reference = {("05AA004", "2020-01"): {"observed": 0, "mean": None}}
        with self.assertRaisesRegex(ValueError, "All-null"):
            verify_monthly(
                reference,
                [
                    {
                        "station_id": "05AA004",
                        "month": "2020-01",
                        "observed": 0,
                        "mean_m3s": 0.0,
                    }
                ],
            )

    def test_aggregate_uses_observed_denominator(self):
        reference = {("05AA004", "2020-01"): {"observed": 20, "mean": 4.0}}
        with self.assertRaisesRegex(ValueError, "denominator"):
            verify_monthly(
                reference,
                [
                    {
                        "station_id": "05AA004",
                        "month": "2020-01",
                        "observed": 31,
                        "mean_m3s": 4.0,
                    }
                ],
            )


if __name__ == "__main__":
    unittest.main()
