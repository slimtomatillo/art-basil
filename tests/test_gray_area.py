# Run with the project's Python: python -m unittest discover -s tests
#
# Gray Area (WEBSITE-150): its gallery page lists the current show, upcoming ones and every past one.
# The fixture is a trimmed copy of the markup captured on 2026-12-03. No network.
import datetime as dt
import os
import sys
import unittest
from unittest import mock

from bs4 import BeautifulSoup

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
import tagging
from images import resized_image_url
from scrapers.sf import gray_area
from scrapers.tor import _common

TODAY = dt.date(2026, 12, 3)


def card(href, image, heading):
    return (f'<div class="item"><a class="item-link" href="{href}"><div class="image" '
            f'style="background-image: url({image});"></div><h5 class="item-title">{heading}</h5></a></div>')


PAGE = ('<section class="p2 featured-items light"><div class="wrap">'
        + card('/initiative/machine-vitrine/', 'https://x/v.png',
               '<span>Machine Vitrine</span><br> <b>Tori Sommerhof:<br><i>Requiem Aternum</i></b> (2026)')
        + card('/event/protobyte/', 'https://x/p.jpg',
               '<span>Gallery Spotlight</span><br><b>Ira Greenberg:<br><i>Protobyte Phylogeny</i></b><br>'
               '<span>November 1, 2026 – January 10, 2027</span>')
        + '</div></section><section class="p2 featured-items medium"><div class="wrap">'
        + card('/event/modal/', 'https://x/m.jpg',
               '<span>Exhibition </span><br><span><b>Modal x Gray Area Commissions</b></span><br><b><i>Scaling Intelligence</i></b>'
               '<br><span>October 28 – November 1, 2026</span>')
        + '</div></section>')

SHOW = ('<section class="body-text dark"><p>The Gray Area Gallery is open during regular hours and public events. '
        'Check our Gallery Hours and Visitor Information for current hours at the venue.</p></section>'
        '<section class="body-text white"><p>Ira Greenberg’s Protobytes are artificial life forms grown from code and '
        'mathematics, born, bred and retired in a cloud simulation that visitors can add creatures to.</p></section>')


def run():
    stored = []
    pages = {gray_area.PAGE_URL: PAGE, '/event/protobyte/': SHOW}

    def fetch(url, *a, **k):
        return BeautifulSoup(pages[url], 'html.parser') if url in pages else None

    with mock.patch.object(gray_area, 'fetch_and_parse', side_effect=fetch), \
            mock.patch.object(gray_area, 'region_today', return_value=TODAY), \
            mock.patch.object(_common, 'region_today', return_value=TODAY), \
            mock.patch.object(_common, 'process_event', side_effect=lambda d, r: stored.append(d)):
        gray_area.scrape_gray_area(env='prod')
    return stored


class GrayAreaTest(unittest.TestCase):
    def test_keeps_the_dated_current_show_and_skips_undated_and_past(self):
        events = run()
        self.assertEqual([e['name'] for e in events], ['Ira Greenberg: Protobyte Phylogeny'])
        e = events[0]
        self.assertEqual((e['venue'], e['phase']), ('Gray Area', 'current'))
        self.assertEqual(e['dates'], {'start': dt.date(2026, 11, 1), 'end': dt.date(2027, 1, 10)})
        self.assertIn({'link': resized_image_url('https://x/p.jpg'), 'description': 'Image'}, e['links'])

    def test_description_skips_the_hours_blurb(self):
        self.assertTrue(run()[0]['description'].startswith('Ira Greenberg’s Protobytes'))


class NewMediaTagTest(unittest.TestCase):
    def tags(self, name, description=''):
        return tagging.content_tags({'name': name, 'description': description, 'venue': 'Some Gallery'})

    def test_tags_tech_art(self):
        self.assertIn('new-media', self.tags('Protobyte Phylogeny', 'An interactive artificial life simulation.'))
        self.assertIn('new-media', self.tags('Lauren Lee McCarthy', 'Generative art and creative coding.'))

    def test_a_bare_interactive_does_not_tag(self):
        self.assertNotIn('new-media', self.tags('The Art of Rube Goldberg', 'A playful, interactive show for families.'))


if __name__ == '__main__':
    unittest.main()
