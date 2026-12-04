# Run with the project's Python (needs its dependencies): python -m unittest discover -s tests
import datetime as dt
import os
import sys
import unittest
from unittest import mock

from bs4 import BeautifulSoup

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from scrapers.sf import catharine_clark_gallery, sfo_museum, somarts
from scrapers.tor import _common

TODAY = dt.date(2026, 12, 4)


def run(module, func, pages):
    """Run one scraper over fake pages (a list, one per request); returns {name: stored event}."""
    soups = iter(BeautifulSoup(p, 'html.parser') for p in pages)
    stored = []
    with mock.patch.object(module, 'fetch_and_parse', lambda url, headers=None: next(soups, None)), \
            mock.patch.object(module, 'region_today', lambda region: TODAY, create=True), \
            mock.patch.object(_common, 'region_today', lambda region: TODAY), \
            mock.patch.object(_common, 'process_event', lambda details, region: stored.append(details)):
        getattr(module, func)(env='prod')
    return {e['name']: e for e in stored}


def sfo_card(title, dates, *place):
    details = ''.join(f'<div>{d}</div>' for d in (dates,) + place)
    return (f'<div class="item-wrapper"><a href="/exhibitions/{title[:5]}"><div class="grid-item">'
            f'<div class="grid-item--hover-wrapper"><div class="text-xxs">{details}</div></div></div>'
            f'<div class="list-item"><img src="/pics/{title[:5]}.jpg"><div class="text-lg">{title}</div></div></a></div>')


class SfoMuseumTest(unittest.TestCase):
    def test_dated_gallery_shows_are_read_and_continuous_kids_and_aviation_library_ones_are_left_out(self):
        page_one = '<div class="view-exhibition-grid">' + ''.join([
            sfo_card('One Step Beyond: Fortune-Telling and the Paranormal', 'Sep 05, 2026 - Aug 22, 2027', 'Terminal 2', 'Gallery 2A'),
            sfo_card('Harvey Milk: Messenger of Hope', 'Continuous', 'Harvey Milk Terminal 1'),
            sfo_card('Kids’ Spot: Tree Town', 'Jan 01, 2026 - Dec 31, 2027', 'Harvey Milk Terminal 1', 'Play Area 1F'),
            sfo_card('Destination: San Francisco', 'May 09, 2026 - Jan 10, 2027', 'Dianne Feinstein International Terminal',
                     'Aviation Museum & Library, Departures Level 3'),
        ]) + '</div>'
        page_two = '<div class="view-exhibition-grid">' + sfo_card(
            'Old Show', 'Jan 01, 2025 - Feb 01, 2025', 'Terminal 3') + '</div>'
        events = run(sfo_museum, 'scrape_sfo_museum', [page_one, page_two, '<div></div>'])
        self.assertEqual(list(events), ['One Step Beyond: Fortune-Telling and the Paranormal'])
        show = events['One Step Beyond: Fortune-Telling and the Paranormal']
        self.assertEqual(show['dates'], {'start': dt.date(2026, 9, 5), 'end': dt.date(2027, 8, 22)})
        self.assertIn('museum', show['tags'])
        self.assertIn('Terminal 2', show['description'])
        self.assertTrue(any(l['description'] == 'Image' for l in show['links']))

    def test_a_second_page_is_read(self):
        one = '<div class="view-exhibition-grid">' + sfo_card('Show A', 'Nov 01, 2026 - Jan 01, 2027', 'Terminal 3') + '</div>'
        two = '<div class="view-exhibition-grid">' + sfo_card('Show B', 'Nov 01, 2026 - Jan 01, 2027', 'Terminal 2') + '</div>'
        events = run(sfo_museum, 'scrape_sfo_museum', [one, two, '<div></div>'])
        self.assertEqual(sorted(events), ['Show A', 'Show B'])


class SomartsTest(unittest.TestCase):
    def test_a_run_over_two_lines_is_read_with_its_page_and_a_finished_show_is_dropped(self):
        page = ('<main><a href="https://somarts.org/exhibition/shadows/">In the Shadows of the West</a>'
                '<p>Exhibitions</p><p>In the Shadows of the West</p><p>January 23, 2027 -</p><p>March 26, 2027</p>'
                '<p>England Hidalgo At The Ramp Gallery</p><p>October 16, 2026 -</p><p>November 20, 2026</p></main>')
        events = run(somarts, 'scrape_somarts', [page])
        self.assertEqual(list(events), ['In the Shadows of the West'])
        show = events['In the Shadows of the West']
        self.assertEqual(show['dates'], {'start': dt.date(2027, 1, 23), 'end': dt.date(2027, 3, 26)})
        self.assertEqual(show['phase'], 'future')
        self.assertEqual(show['links'][0]['link'], 'https://somarts.org/exhibition/shadows/')


class CatharineClarkTest(unittest.TestCase):
    def test_both_gallery_shows_are_read(self):
        def item(title, dates):
            return (f'<li><a href="/exhibitions/1-{title[:4]}/overview/"><div class="content"><h2>{title}</h2>'
                    f'<div class="date">{dates}</div></div></a></li>')
        page = '<ul>' + item('Stacey Steers: The Stars Watch from Long Ago', 'November 14, 2026 - January 2, 2027') + \
               item('Julie Heffernan: Nature Morte', 'November 14, 2026 - January 2, 2027') + '</ul>'
        events = run(catharine_clark_gallery, 'scrape_catharine_clark_gallery', [page])
        self.assertEqual(sorted(events), ['Julie Heffernan: Nature Morte', 'Stacey Steers: The Stars Watch from Long Ago'])
        self.assertEqual(events['Julie Heffernan: Nature Morte']['dates'], {'start': dt.date(2026, 11, 14), 'end': dt.date(2027, 1, 2)})


if __name__ == '__main__':
    unittest.main()
