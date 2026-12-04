# Run with the project's Python (needs its dependencies): python -m unittest discover -s tests
import datetime as dt
import os
import sys
import unittest
from unittest import mock

from bs4 import BeautifulSoup

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from scrapers.la import academy_museum, autry_museum, dataland, long_beach_museum_of_art
from scrapers.tor import _common

TODAY = dt.date(2026, 12, 4)


def run(module, func, pages):
    """Run one scraper over fake pages ({url fragment: lines}); returns {name: stored event}."""
    def fake_fetch(url, headers=None):
        for fragment, lines in pages.items():
            if url.endswith(fragment):
                return BeautifulSoup('<main>' + ''.join(f'<p>{l}</p>' for l in lines) + '</main>', 'html.parser')
        return None
    stored = []
    with mock.patch.object(module, 'fetch_and_parse', fake_fetch), \
            mock.patch.object(module, 'region_today', lambda region: TODAY, create=True), \
            mock.patch.object(_common, 'region_today', lambda region: TODAY), \
            mock.patch.object(_common, 'process_event', lambda details, region: stored.append(details)):
        getattr(module, func)(env='prod')
    return {e['name']: e for e in stored}


class AcademyMuseumTest(unittest.TestCase):
    def test_dated_shows_are_read_once_permanent_displays_are_skipped_and_a_second_title_line_is_joined(self):
        events = run(academy_museum, 'scrape_academy_museum', {'/exhibitions/current': [
            'Exhibitions', 'The Horror Show', 'September 26, 2026–July 25, 2027',
            'Hollywoodland: Jewish Founders', 'Ongoing',
            'Closing Soon', 'We Are There: The Power of Documentary', 'October 8, 2026–January 17, 2027',
            'The Godfather', 'Photo Experience', 'September 1, 2023–April 4, 2027',
            'The Horror Show', 'September 26, 2026–July 25, 2027']})
        self.assertEqual(sorted(events), ['The Godfather: Photo Experience', 'The Horror Show',
                                          'We Are There: The Power of Documentary'])
        self.assertEqual(events['The Horror Show']['dates'], {'start': dt.date(2026, 9, 26), 'end': dt.date(2027, 7, 25)})


class AutryMuseumTest(unittest.TestCase):
    def test_current_shows_are_read_and_ongoing_galleries_skipped(self):
        events = run(autry_museum, 'scrape_autry_museum', {'/exhibitions': [
            'On View', 'Life, Liberty, and Los Angeles', 'May 30, 2026 - January 31, 2027',
            'Miss Velma in the City of Angels', 'Ongoing', 'Cowboy Gallery', 'Ongoing']})
        self.assertEqual(sorted(events), ['Life, Liberty, and Los Angeles'])
        self.assertEqual(events['Life, Liberty, and Los Angeles']['phase'], 'current')


class LongBeachMuseumOfArtTest(unittest.TestCase):
    def test_the_title_is_the_line_after_its_dates_and_the_address_block_is_not_a_show(self):
        events = run(long_beach_museum_of_art, 'scrape_long_beach_museum_of_art', {
            '/exhibitions': ['Current Exhibitions', 'October 16, 2026—February 28, 2027',
                             'Mario Ayala and Alfonso Gonzalez Jr.', 'LBMA Ocean', '2300 E Ocean Blvd, Long Beach, CA'],
            '/exhibitions/upcoming': ['March 26, 2027—September 5, 2027', 'Quinn',
                                      'LBMA Ocean', '2300 E Ocean Blvd, Long Beach, CA']})
        self.assertEqual(sorted(events), ['Mario Ayala and Alfonso Gonzalez Jr.', 'Quinn'])
        self.assertEqual(events['Quinn']['phase'], 'future')


class DatalandTest(unittest.TestCase):
    def test_the_exhibition_is_named_by_its_link_not_by_the_on_view_now_menu_item(self):
        page = ('<nav><a href="/exhibitions/machine-dreams-rainforest">On View Now</a></nav>'
                '<p>On View</p><p>Through January 31, 2027</p><p>connectome</p>'
                '<a href="/exhibitions/machine-dreams-rainforest">Machine Dreams: Rainforest</a>')
        stored = []
        with mock.patch.object(dataland, 'fetch_and_parse', lambda url: BeautifulSoup(page, 'html.parser')), \
                mock.patch.object(dataland, 'region_today', lambda region: TODAY), \
                mock.patch.object(_common, 'region_today', lambda region: TODAY), \
                mock.patch.object(_common, 'process_event', lambda details, region: stored.append(details)):
            dataland.scrape_dataland(env='prod')
        self.assertEqual([e['name'] for e in stored], ['Machine Dreams: Rainforest'])
        self.assertIn('new-media', stored[0]['tags'])
        self.assertEqual(stored[0]['dates']['end'], dt.date(2027, 1, 31))


if __name__ == '__main__':
    unittest.main()
