"""Bartolini Gallery, 20 Avenue of the Flags, San Rafael: the Marin County Department of Cultural Services' gallery
for local artists (WEBSITE-152).

Read from MarinArts.org (the Marin Cultural Association's calendar), not from the county's own page. The county page
(marincounty.gov) is Cloudflare-blocked from GitHub's servers and needs the paid proxy (25 credits a refresh), prints
its dates without a year in the title ("..., November 19 – January 29"), and shows only the show on now. MarinArts.org
loads without the proxy, gives full dates ("Nov 19, 2026 - Jan 29, 2027") and lists the gallery's upcoming shows as well
as its past ones, so a show appears before it opens.

The venue page has an "upcoming" list and a "past" list of events at the gallery, each with a title, a run of dates and
a link to the event's page. The event page carries a description and a picture as structured data. One-day events (an
opening day) and openings are listed beside the exhibitions and are not exhibitions, so they are left out.
"""
import html
import json
import logging
import re

from date_parsing import parse_date_text
from processing import region_today
from scrapers.tor._common import publish
from utils import fetch_and_parse

VENUE_URL = 'https://www.marinarts.org/venue/bartolini-gallery/'
VENUE = 'Bartolini Gallery'
_LISTS = ('apollo-view-more-upcomming-container', 'apollo-view-more-past-container')   # sic: the site's spelling
_NOT_AN_EXHIBITION = re.compile(r'^(opening|closing|reception|artist (talk|reception))\b', re.I)
_MAX_DESCRIPTION = 400


def _event_page(url):
    """(description, picture) from an event page's structured data; (None, None) if it can't be read."""
    soup = fetch_and_parse(url)
    if soup is None:
        return None, None
    for script in soup.find_all('script', type='application/ld+json'):
        try:
            data = json.loads(script.string or '')
        except ValueError:
            continue
        if isinstance(data, dict) and data.get('@type') == 'Event':
            title = html.unescape(data.get('name') or '').strip()
            # The text opens with an "Exhibition Dates:" line and the title again; the description is what follows
            paragraphs = [' '.join(html.unescape(p).split()) for p in re.split(r'\r?\n\s*\r?\n', data.get('description') or '')]
            paragraphs = [p for p in paragraphs if len(p) > 40 and p != title and not p.lower().startswith('exhibition dates')]
            description = ' '.join(paragraphs)
            if len(description) > _MAX_DESCRIPTION:
                description = description[:_MAX_DESCRIPTION].rsplit(' ', 1)[0]
            image = data.get('image')
            return description or None, image if isinstance(image, str) and image.startswith('http') else None
    return None, None


def scrape_bartolini_gallery(env='prod', region='sf'):
    """Scrape and process the exhibitions on the Bartolini Gallery's MarinArts.org page."""
    today = region_today(region)
    soup = fetch_and_parse(VENUE_URL)
    if soup is None:
        logging.warning("Bartolini Gallery: could not fetch the MarinArts.org venue page; existing data kept.")
        return
    items = [item for list_id in _LISTS for container in [soup.find(id=list_id)] if container is not None
             for item in container.select('.more-ct')]
    if not items:
        logging.warning("Bartolini Gallery: no events found on the MarinArts.org venue page; existing data kept.")
        return
    found = 0
    seen = set()
    for item in items:
        link = item.select_one('h3 a[href]')
        date_tag = item.select_one('.p-date')
        if link is None or date_tag is None:
            continue
        name = ' '.join(link.get_text(' ').split())
        start_date, end_date = parse_date_text(' '.join(date_tag.get_text(' ').split()), today)
        # A one-day listing or an opening is an event at the gallery, not an exhibition
        if not (start_date and end_date and end_date > start_date) or _NOT_AN_EXHIBITION.match(name):
            continue
        # Past shows are dropped by publish(); don't fetch their pages
        if end_date < today:
            continue
        description, image = _event_page(link['href'])
        found += publish(env, region, VENUE, name, start_date, end_date, link['href'], tag='gallery',
                         description=description, seen=seen, image=image)
    if not found:
        logging.info("Bartolini Gallery: no current or upcoming exhibition listed on MarinArts.org; existing data kept.")
