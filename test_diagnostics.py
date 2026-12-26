import unittest
from datetime import date, datetime, timedelta
from statistics import fmean

from diagnostics import decompose, leave_window_out, load_forecasts, time_band


class DiagnosticsTests(unittest.TestCase):
    def test_signed_contributions_share_the_same_denominator(self):
        self.assertEqual(decompose([-6, 3, 0]), (2, 1, 3))

    def test_bands_cover_the_original_rush_hours(self):
        self.assertEqual([h for h in range(24) if time_band(h) == "AM"], [7, 8, 9])
        self.assertEqual([h for h in range(24) if time_band(h) == "PM"], [17, 18, 19])

    def test_keep_empty_calendar_days_and_weight_hours_equally(self):
        start = date(2012, 10, 1)
        data = {datetime(2012, 10, 1, 8): (0, 6),
                datetime(2012, 10, 3, 8): (3, 0),
                datetime(2012, 10, 3, 9): (0, 0)}
        gaps = leave_window_out(data, start, date(2012, 10, 4), days=1)
        self.assertEqual(list(gaps.values()), [1.5, -1.0, -6.0])
        with self.assertRaises(ValueError):
            leave_window_out({}, start, date(2012, 10, 4), days=1)

    def test_frozen_predictions_and_brute_force_exclusions(self):
        rows = load_forecasts()
        self.assertEqual(len(rows), 2101)
        gaps = leave_window_out(rows)
        self.assertEqual(len(gaps), 86)
        for first, gap in gaps.items():
            after = first + timedelta(days=7)
            keep = [e for t, e in rows.items() if not first <= t.date() < after]
            self.assertAlmostEqual(gap, fmean(abs(m) for m, _ in keep)
                                   - fmean(abs(b) for _, b in keep))
        self.assertAlmostEqual(min(gaps.values()), -7.228015097609791)
        self.assertAlmostEqual(max(gaps.values()), -3.44567657270844)
