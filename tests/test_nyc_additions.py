# Run with the project's Python (needs its dependencies): python -m unittest discover -s tests
import datetime as dt
import os
import sys
import unittest
from unittest import mock

from bs4 import BeautifulSoup

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from scrapers.nyc import galleries, grey_art_museum, leslie_lohman_museum, socrates_sculpture_park
from scrapers.tor import _common

TODAY = dt.date(2026, 12, 4)


def run(module, func, pages):
    """Run one institution scraper over fake pages ({url ending: lines}); returns {name: stored event}."""
    def fake_fetch(url, headers=None):
        for ending, lines in pages.items():
            if url.endswith(ending):
                return BeautifulSoup('<main>' + ''.join(f'<p>{l}</p>' for l in lines) + '</main>', 'html.parser')
        return None
    stored = []
    with mock.patch.object(module, 'fetch_and_parse', fake_fetch), \
            mock.patch.object(module, 'region_today', lambda region: TODAY, create=True), \
            mock.patch.object(_common, 'region_today', lambda region: TODAY), \
            mock.patch.object(_common, 'process_event', lambda details, region: stored.append(details)):
        getattr(module, func)(env='prod')
    return {e['name']: e for e in stored}


class LeslieLohmanTest(unittest.TestCase):
    def test_on_view_shows_are_read_once_with_the_queer_tag_and_past_ones_dropped(self):
        events = run(leslie_lohman_museum, 'scrape_leslie_lohman_museum', {'/exhibitions': [
            'ON VIEW', 'Soft Spaces: Sean Desiree and Shikeith', 'Nov 18, 2026 - Jan 03, 2027', 'more',
            'PAST', 'Rocío García: The Object of Power is Power', 'May 06, 2026 - Sep 20, 2026', 'more',
            'ON VIEW', 'Soft Spaces: Sean Desiree and Shikeith', 'Nov 18, 2026 - Jan 03, 2027', 'more']})
        self.assertEqual(list(events), ['Soft Spaces: Sean Desiree and Shikeith'])
        self.assertIn('queer', events['Soft Spaces: Sean Desiree and Shikeith']['tags'])


class GreyArtMuseumTest(unittest.TestCase):
    def test_the_title_follows_its_dates_and_a_leading_by_is_dropped(self):
        events = run(grey_art_museum, 'scrape_grey_art_museum', {
            '/exhibitions': ['September 9, 2026—January 30, 2027', 'by Alison Knowles: A Retrospective (1960–2022)',
                             'Grey Art Museum', '18 Cooper Square'],
            '/exhibitions/upcoming': ['February 26, 2027—July 3, 2027', 'Modernisms Now']})
        self.assertEqual(sorted(events), ['Alison Knowles: A Retrospective (1960–2022)', 'Modernisms Now'])
        self.assertEqual(events['Modernisms Now']['phase'], 'future')


class SocratesTest(unittest.TestCase):
    def test_the_title_is_the_line_after_the_dates_not_the_artists(self):
        events = run(socrates_sculpture_park, 'scrape_socrates_sculpture_park', {'/exhibitions/': [
            'On View', 'May 11, 2026 – April 30, 2027', 'Homecoming: Chakaia Booker', 'Chakaia Booker',
            'Past Exhibitions', 'June 06, 2025 – April 06, 2026', 'The Socrates Annual 2025: Up/Rooted', 'Natalia Nakazawa']})
        self.assertEqual(list(events), ['Homecoming: Chakaia Booker'])


class AlmineRechTest(unittest.TestCase):
    def test_a_long_title_with_commas_is_kept_after_the_artist(self):
        lines = ['New York', 'James Turrell', 'Something Old, Something New, Something Borrowed, Something Blue',
                 'Nov 12, 2026 — Mar 06, 2027']
        name, start, end = galleries.read_card(lines, galleries.SPECS['Almine Rech'], TODAY)
        self.assertEqual(name, 'James Turrell: Something Old, Something New, Something Borrowed, Something Blue')
        self.assertEqual((start, end), (dt.date(2026, 11, 12), dt.date(2027, 3, 6)))

    def test_another_citys_show_is_left_out(self):
        lines = ['Shanghai', 'Tom Wesselmann', 'The Greatness of the Everyday', 'Nov 9, 2026 — Jan 9, 2027']
        self.assertIsNone(galleries.read_card(lines, galleries.SPECS['Almine Rech'], TODAY))


class BitformsTest(unittest.TestCase):
    def test_a_run_without_a_start_year_is_read(self):
        lines = ['LaJuné McMillian', 'To See for Oneself', 'October 29 – January 9, 2027', 'New York City', 'Details']
        name, start, end = galleries.read_card(lines, galleries.SPECS['bitforms gallery'], TODAY)
        self.assertEqual(name, 'LaJuné McMillian: To See for Oneself')
        self.assertEqual((start, end), (dt.date(2026, 10, 29), dt.date(2027, 1, 9)))


if __name__ == '__main__':
    unittest.main()
