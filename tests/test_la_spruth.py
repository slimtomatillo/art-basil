# Sprüth Magers Los Angeles: an upcoming show can name its reception between the dates and the city. No network, no data.
import datetime as dt
import os
import sys
import unittest
from unittest import mock

from bs4 import BeautifulSoup

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from scrapers.la import spruth_magers_los_angeles as spruth
from scrapers.tor import _common

TODAY = dt.date(2026, 12, 21)
PAGE = ('<main><p>George Condo</p><p>Paintings for an Opera</p><p>February 5–April 24, 2027</p>'
        '<p>Public reception: Thursday, February 4, 6–8pm</p><p>Los Angeles</p><p>About the show.</p>'
        '<p>Someone Else</p><p>A Show</p><p>January 9–March 1, 2027</p><p>London</p></main>')


class SpruthTest(unittest.TestCase):
    def test_a_reception_line_does_not_hide_the_show_and_other_cities_stay_out(self):
        stored = []
        soup = lambda url, *a, **k: BeautifulSoup(PAGE, 'html.parser') if url == spruth.URLS[1] else None
        with mock.patch.object(spruth, 'fetch_and_parse', side_effect=soup), \
                mock.patch.object(spruth, 'region_today', return_value=TODAY), \
                mock.patch.object(_common, 'region_today', return_value=TODAY), \
                mock.patch.object(_common, 'process_event', side_effect=lambda d, r: stored.append(d)):
            spruth.scrape_spruth_magers_los_angeles(env='prod')
        self.assertEqual([e['name'] for e in stored], ['George Condo: Paintings for an Opera'])
        self.assertEqual(stored[0]['dates'], {'start': dt.date(2027, 2, 5), 'end': dt.date(2027, 4, 24)})


if __name__ == '__main__':
    unittest.main()
