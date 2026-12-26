# Gallery TPW: a run within one month, and last year printed for a January opening. No network, no data.
import datetime as dt
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from scrapers.tor import gallery_tpw as tpw

TODAY = dt.date(2026, 12, 26)


class GalleryTpwDatesTest(unittest.TestCase):
    def test_a_run_within_one_month_is_recognised(self):
        self.assertTrue(tpw._RANGE_RE.match('January 6-30, 2026'))
        self.assertTrue(tpw._RANGE_RE.match('November 6, 2026 - January 30, 2027'))
        self.assertFalse(tpw._RANGE_RE.match('Opening January 6, 2027'))

    def test_last_year_on_a_january_opening_is_moved_on(self):
        self.assertEqual(tpw._fix_year(dt.date(2026, 1, 6), dt.date(2026, 1, 30), TODAY),
                         (dt.date(2027, 1, 6), dt.date(2027, 1, 30)))

    def test_a_show_that_just_ended_stays_ended(self):
        run = dt.date(2026, 11, 6), dt.date(2026, 12, 12)
        self.assertEqual(tpw._fix_year(*run, TODAY), run)


if __name__ == '__main__':
    unittest.main()
