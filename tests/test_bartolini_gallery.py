# Run with the project's Python (needs its dependencies): python -m unittest discover -s tests
#
# Bartolini Gallery (WEBSITE-152), read from MarinArts.org. The fixtures are trimmed copies of the venue page and an
# event page's markup captured on 2026-12-03. No network.
import datetime as dt
import json
import os
import sys
import unittest
from unittest import mock

from bs4 import BeautifulSoup

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
import main
from scrapers.sf import bartolini_gallery as gallery
from scrapers.tor import _common

TODAY = dt.date(2026, 12, 3)           # not a day the county page is looked at
CHECK_DAY = dt.date(2026, 12, 10)       # one that is (the date number divides by 8)
EVENT_URL = 'https://marinarts.org/event/industrial-art-magic-recent-work-from-the-marin-model-shop-alumni/'
OPENING_URL = 'https://marinarts.org/event/opening-day-of-industrial-art-magic-recent-work-from-the-marin-model-shop-alumni/'
PICTURE = 'https://marinarts.org/wp-content/uploads/sites/marinarts.org/images/2026/11/event-featured-Industrial.jpg'

ITEM = '''<div class="more-ct custom"><div class="event-thumbs-up-next-the-title"><h3><a href="{url}">{title}</a></h3></div>
<p class="meta auth">Presented by <a href="x">Marin County Department of Cultural Services</a> <span class="venue-event">at
<a href="https://marinarts.org/venue/bartolini-gallery/">Bartolini Gallery</a></span></p>
<p class="p-date">
            {dates}            </p></div>'''


def venue_page(upcoming=(), past=()):
    def block(list_id, items):
        return f'<div id="{list_id}"><div class="more-frm-itm">{"".join(ITEM.format(**i) for i in items)}</div></div>'
    return (f'<html><body><h1>Bartolini Gallery</h1>{block("apollo-view-more-upcomming-container", upcoming)}'
            f'{block("apollo-view-more-past-container", past)}</body></html>')


def event_page(description, image=PICTURE, title='Industrial Art &amp; Magic: Recent Work from the Marin Model Shop Alumni'):
    data = {'@context': 'https://schema.org', '@type': 'Event', 'name': title, 'description': description, 'image': image}
    return f'<html><head><script type="application/ld+json">{json.dumps(data)}</script></head><body></body></html>'


SHOW = {'url': EVENT_URL, 'title': 'Industrial Art &amp; Magic: Recent Work from the Marin Model Shop Alumni',
        'dates': 'Nov 19, 2026 - Jan 29, 2027'}
OPENING = {'url': OPENING_URL, 'title': 'Opening Day of Industrial Art &amp; Magic: Recent Work from the Marin Model Shop Alumni',
           'dates': 'Nov 19, 2026'}
DESCRIPTION = ("Exhibition Dates:\r\n* November 19, 2026 — January 29, 2027\r\n\r\n"
               "Industrial Art &amp; Magic: Recent Work from the Marin Model Shop Alumni\r\n\r\n"
               "For decades, the artists and craftspeople of Industrial Light &amp; Magic's legendary shops brought "
               "unforgettable worlds to life on screen.\r\n\r\nThe exhibit includes works by a dozen artists.")


COUNTY_PAGE = '''<main><article><h2 class="usa-paragraph__title"><span> Industrial Art &amp; Magic: Recent Work from the Marin Model Shop Alumni, November 19 \u2013 January 29 </span></h2>
<div class="marin-prose"><div><p>For decades, the artists and craftspeople of Industrial Light &amp; Magic brought worlds to life.</p>
<p>The exhibit includes works by a dozen artists.</p></div></div>
<img src="https://assets.marincounty.gov/marincounty-prod/public/2026-10/Jeff%20Mann.jpg?VersionId=abc">
<h2 class="usa-paragraph__title"><span>Gallery Location and Hours</span></h2><div class="marin-prose"><p>20 Avenue of the Flags</p></div>
<h2>Related</h2></article></main>'''
COUNTY_NO_SHOW = '<main><article><h2 class="usa-paragraph__title"><span>Gallery Location and Hours</span></h2><div class="marin-prose"><p>20 Avenue of the Flags</p></div></article></main>'


def run(venue_html, pages=None, today=TODAY):
    """Run the scraper over a venue page and {page url: page html}; returns (stored events, urls fetched)."""
    stored, fetched = [], []

    def fake_fetch(url, headers=None):
        fetched.append(url)
        html = venue_html if url == gallery.VENUE_URL else (pages or {}).get(url)
        return BeautifulSoup(html, 'html.parser') if html else None

    with mock.patch.object(gallery, 'fetch_and_parse', side_effect=fake_fetch), \
            mock.patch.object(gallery, 'region_today', return_value=today), \
            mock.patch.object(_common, 'region_today', return_value=today), \
            mock.patch.object(_common, 'process_event', side_effect=lambda d, r: stored.append(d)):
        gallery.scrape_bartolini_gallery(env='prod')
    return stored, fetched


class Bartolini(unittest.TestCase):
    def test_a_show_is_read_with_dates_description_and_picture(self):
        stored, _ = run(venue_page(upcoming=[SHOW]), {EVENT_URL: event_page(DESCRIPTION)})
        self.assertEqual(len(stored), 1)
        show = stored[0]
        self.assertEqual(show['name'], 'Industrial Art & Magic: Recent Work from the Marin Model Shop Alumni')
        self.assertEqual(show['venue'], 'Bartolini Gallery')
        self.assertEqual(show['phase'], 'current')
        self.assertEqual(show['dates'], {'start': dt.date(2026, 11, 19), 'end': dt.date(2027, 1, 29)})
        self.assertIn('gallery', show['tags'])
        # The "Exhibition Dates" line and the repeated title are not part of the description
        self.assertTrue(show['description'].startswith('For decades, the artists'))
        self.assertNotIn('Exhibition Dates', show['description'])
        self.assertIn("Industrial Light & Magic's", show['description'])              # entities are decoded
        self.assertEqual(show['links'][0], {'link': EVENT_URL, 'description': 'Event Page'})
        self.assertEqual([l['link'] for l in show['links'] if l['description'] == 'Image'], [PICTURE])

    def test_a_show_that_has_not_opened_yet_is_future(self):
        later = dict(SHOW, title='Next Show', dates='Feb 4 - Apr 30, 2027', url='https://marinarts.org/event/next/')
        stored, _ = run(venue_page(upcoming=[later]), {})
        self.assertEqual(stored[0]['phase'], 'future')
        self.assertEqual(stored[0]['dates'], {'start': dt.date(2027, 2, 4), 'end': dt.date(2027, 4, 30)})

    def test_openings_and_one_day_events_are_not_exhibitions(self):
        week = dict(SHOW, title='Opening Week — Next Show', dates='Dec 1 - Dec 7, 2026', url='https://marinarts.org/event/w/')
        stored, _ = run(venue_page(upcoming=[SHOW, OPENING, week]), {EVENT_URL: event_page(DESCRIPTION)})
        self.assertEqual([d['name'][:10] for d in stored], ['Industrial'])

    def test_past_shows_are_dropped_and_their_pages_not_fetched(self):
        old = dict(SHOW, title='Formative Influence', dates='Aug 19 - Nov 10, 2026', url='https://marinarts.org/event/f/')
        stored, fetched = run(venue_page(upcoming=[SHOW], past=[old, OPENING]), {EVENT_URL: event_page(DESCRIPTION)})
        self.assertEqual(len(stored), 1)
        self.assertEqual(fetched, [gallery.VENUE_URL, EVENT_URL])

    def test_a_show_still_appears_if_its_event_page_cannot_be_read(self):
        stored, _ = run(venue_page(upcoming=[SHOW]), {})
        self.assertEqual(len(stored), 1)
        self.assertIsNone(stored[0]['description'])
        self.assertEqual([l['description'] for l in stored[0]['links']], ['Event Page'])

    def test_unreachable_page_or_a_page_without_lists_stores_nothing(self):
        self.assertEqual(run(None)[0], [])
        self.assertEqual(run('<html><body><p>Moved</p></body></html>')[0], [])


class CountyPageSecondLook(unittest.TestCase):
    """When MarinArts.org has nothing, the county's own page (25 credits through the proxy) is read, on one day in eight."""
    EMPTY = venue_page()

    def test_a_show_on_marinarts_means_the_county_page_is_not_fetched(self):
        stored, fetched = run(venue_page(upcoming=[SHOW]), {EVENT_URL: event_page(DESCRIPTION)}, today=CHECK_DAY)
        self.assertEqual(len(stored), 1)
        self.assertNotIn(gallery.COUNTY_URL, fetched)

    def test_nothing_on_marinarts_on_a_check_day_reads_the_county_page(self):
        stored, fetched = run(self.EMPTY, {gallery.COUNTY_URL: COUNTY_PAGE}, today=CHECK_DAY)
        self.assertIn(gallery.COUNTY_URL, fetched)
        self.assertEqual(len(stored), 1)             # only the heading with dates is an exhibition
        show = stored[0]
        self.assertEqual(show['name'], 'Industrial Art & Magic: Recent Work from the Marin Model Shop Alumni')
        self.assertEqual(show['venue'], 'Bartolini Gallery')
        self.assertEqual(show['dates'], {'start': dt.date(2026, 11, 19), 'end': dt.date(2027, 1, 29)})   # the year is worked out
        self.assertTrue(show['description'].startswith('For decades'))
        self.assertEqual(show['links'][0], {'link': gallery.COUNTY_URL, 'description': 'Event Page'})
        self.assertEqual([l['link'] for l in show['links'] if l['description'] == 'Image'],
                         ['https://assets.marincounty.gov/marincounty-prod/public/2026-10/Jeff%20Mann.jpg?VersionId=abc'])

    def test_other_days_do_not_spend_credits_on_it(self):
        for day in range(1, 8):
            today = CHECK_DAY + dt.timedelta(days=day)
            _, fetched = run(self.EMPTY, {gallery.COUNTY_URL: COUNTY_PAGE}, today=today)
            self.assertNotIn(gallery.COUNTY_URL, fetched)
        self.assertEqual(gallery.COUNTY_CHECK_EVERY_DAYS, 8)

    def test_marinarts_being_unreachable_or_changed_also_leads_to_the_county_page(self):
        for venue_html in (None, '<html><body><p>Moved</p></body></html>'):
            stored, fetched = run(venue_html, {gallery.COUNTY_URL: COUNTY_PAGE}, today=CHECK_DAY)
            self.assertEqual(len(stored), 1)

    def test_a_county_page_with_no_exhibit_or_that_cannot_be_fetched_stores_nothing(self):
        self.assertEqual(run(self.EMPTY, {gallery.COUNTY_URL: COUNTY_NO_SHOW}, today=CHECK_DAY)[0], [])
        self.assertEqual(run(self.EMPTY, {}, today=CHECK_DAY)[0], [])


class RegistrationTest(unittest.TestCase):
    """The places a new venue must be listed besides its scraper (ADDING_A_REGION.md)."""

    def test_registered_unproxied_and_has_an_address_and_coordinates(self):
        scrapers, _ = main.get_venue_scrapers(selected_regions=['sf'])
        self.assertIn('Bartolini Gallery', scrapers)
        self.assertNotIn('Bartolini Gallery', main.PROXIED_VENUES)               # MarinArts.org needs no paid proxy
        docs = os.path.join(os.path.dirname(__file__), '../docs/data')
        with open(os.path.join(docs, 'sf_venues.json')) as f:
            self.assertIn(gallery.VENUE, json.load(f))
        with open(os.path.join(docs, 'venue_coordinates.json')) as f:
            self.assertIn(gallery.VENUE, json.load(f)['sf'])


if __name__ == '__main__':
    unittest.main()
