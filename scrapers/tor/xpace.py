from utils import fetch_and_parse
from scrapers.tor._common import Listing, page_lines
from processing import region_today
import datetime as dt
import logging
import re

EXHIBITIONS_URL = 'https://xpace.info/whats-on/'
VENUE = 'XPACE Cultural Centre'
# Each show is its title, the artist or artists, then its run over two lines: "October 31, 2026 -" and "December 12, 2026".
_START_RE = re.compile(r'^([A-Z][a-z]+ \d{1,2}, \d{4})\s*-$')
_END_RE = re.compile(r'^([A-Z][a-z]+ \d{1,2}, \d{4})$')


def _date(text):
    return dt.datetime.strptime(text, '%B %d, %Y').date()


def _name(title, artists):
    """A solo show reads "Title: Artist"; a group show lists its artists with commas or "&", so keeps its title."""
    if artists and ',' not in artists and '&' not in artists and len(artists) <= 50:
        return f"{title}: {artists}"
    return title


def scrape_xpace(env='prod', region='tor'):
    """Scrape and process the current and upcoming exhibitions at XPACE Cultural Centre."""
    region_today(region)
    soup = fetch_and_parse(EXHIBITIONS_URL)
    if soup is None:
        logging.warning("XPACE: could not fetch the exhibitions page; existing data kept.")
        return
    lines = page_lines(soup)
    listing = Listing(env, region, VENUE, soup, EXHIBITIONS_URL)
    seen = set()
    for i in range(2, len(lines) - 1):
        start_match, end_match = _START_RE.match(lines[i]), _END_RE.match(lines[i + 1])
        if start_match and end_match:
            try:
                start, end = _date(start_match.group(1)), _date(end_match.group(1))
            except ValueError:
                continue
            listing.add(_name(lines[i - 2], lines[i - 1]), start, end, tag='gallery', seen=seen)
    if not listing.publish():
        logging.warning("XPACE: no exhibitions found; existing data kept.")
