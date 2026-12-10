# Run with the project's Python (needs its dependencies): python -m unittest discover -s tests
import datetime as dt
import os
import sys
import unittest
from unittest import mock

from bs4 import BeautifulSoup

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from scrapers.pdx import pearl_galleries
from scrapers.tor import _common

TODAY = dt.date(2026, 12, 10)


def page(*lines):
    return '<main>' + ''.join(f'<p>{l}</p>' for l in lines) + '</main>'


def run(func, pages, today=TODAY):
    """Run one scraper over fake pages ({url: html}); returns {name: stored event}."""
    stored = []
    with mock.patch.object(pearl_galleries, 'fetch_and_parse',
                           lambda url: BeautifulSoup(pages[url], 'html.parser') if url in pages else None), \
            mock.patch.object(pearl_galleries, 'region_today', lambda region: today), \
            mock.patch.object(_common, 'region_today', lambda region: today), \
            mock.patch.object(_common, 'process_event', lambda details, region: stored.append(details)):
        getattr(pearl_galleries, func)(env='prod')
    return {e['name']: e for e in stored}


class WaterstoneTest(unittest.TestCase):
    HOME = {pearl_galleries.WATERSTONE_HOME: page('SEARCH', 'Be My guest', 'Waterstone members & Guest Artists',
                                                  'December 2 - January 31')}

    def test_the_headline_show_is_read_and_its_years_are_inferred(self):
        events = run('scrape_waterstone_gallery', self.HOME)
        self.assertEqual(events['Be My Guest']['dates'], {'start': dt.date(2026, 12, 2), 'end': dt.date(2027, 1, 31)})

    def test_a_finished_show_left_on_the_page_is_not_read_as_next_years(self):
        self.assertEqual(run('scrape_waterstone_gallery', self.HOME, today=dt.date(2027, 4, 15)), {})


class LauraVincentTest(unittest.TestCase):
    def test_the_home_headline_and_the_list_are_read_and_past_shows_are_dropped(self):
        listed = ''.join(
            f'<li><a href="/exhibitions/{i}/overview/"><div class="content"><h2>{n}</h2><div class="date">{d}</div></div></a></li>'
            for i, (n, d) in enumerate([('Next Artist', '4 Feb - 27 Mar 2027'), ('Old Artist', '3 - 26 Sep 2026')]))
        events = run('scrape_laura_vincent_gallery', {
            pearl_galleries.LAURA_VINCENT_HOME: page('HOME', 'Winter group exhibition', 'december 3 - January 20, 2027'),
            pearl_galleries.LAURA_VINCENT_SHOWS: f'<ul>{listed}</ul>'})
        self.assertEqual(sorted(events), ['Next Artist', 'Winter group exhibition'])
        self.assertEqual(events['Winter group exhibition']['dates'], {'start': dt.date(2026, 12, 3), 'end': dt.date(2027, 1, 20)})
        self.assertEqual(events['Next Artist']['phase'], 'future')


class Gallery114Test(unittest.TestCase):
    def test_the_title_under_the_heading_gets_the_run_from_the_sentence(self):
        events = run('scrape_gallery_114', {pearl_galleries.GALLERY_114_URL: page(
            'Current Exhibition', 'Past Exhibitions', 'Current Exhibition', 'Present Perfect', 'Gallery 114 Member Show',
            'From December 3rd to January 2nd, Gallery 114 proudly presents our annual holiday members’ show,')})
        self.assertEqual(list(events), ['Present Perfect'])
        self.assertEqual(events['Present Perfect']['dates'], {'start': dt.date(2026, 12, 3), 'end': dt.date(2027, 1, 2)})


if __name__ == '__main__':
    unittest.main()
