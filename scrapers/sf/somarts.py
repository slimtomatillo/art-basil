"""SOMArts Cultural Center, 934 Brannan St, San Francisco: its exhibitions.

https://somarts.org/exhibitions/ lists every exhibition, past and to come, as a title followed by the run over
two lines ("January 23, 2027 -" and "March 26, 2027"), the same way XPACE's page reads, and each links to its
own page under /exhibition/. The list is paged ("Load More"); the first page holds the newest, which is
all that is current or upcoming. The page's first block is a menu with the next event and exhibition and
no end dates, so it is skipped by reading only the dated pairs.
"""
import datetime as dt
import logging
import re

from bs4 import BeautifulSoup

from processing import region_today
from scrapers.tor._common import Listing, page_lines
from utils import fetch_and_parse

LIST_URL = 'https://somarts.org/exhibitions/'
VENUE = 'SOMArts'
_START = re.compile(r'^([A-Z][a-z]+ \d{1,2}, \d{4})\s*-$')
_END = re.compile(r'^([A-Z][a-z]+ \d{1,2}, \d{4})$')


def _date(text):
    return dt.datetime.strptime(text, '%B %d, %Y').date()


def scrape_somarts(env='prod', region='sf'):
    """Scrape and process the current and upcoming exhibitions at SOMArts."""
    region_today(region)
    soup = fetch_and_parse(LIST_URL)
    if soup is None:
        logging.warning("SOMArts: could not fetch the exhibitions page; existing data kept.")
        return
    lines = page_lines(soup)
    links = {' '.join(a.get_text(' ').split()): a['href'] for a in soup.select('a[href*="/exhibition/"]')
             if a.get_text(strip=True)}
    listing = Listing(env, region, VENUE, soup, LIST_URL)
    seen = set()
    for i in range(1, len(lines) - 1):
        start_match, end_match = _START.match(lines[i]), _END.match(lines[i + 1])
        if not (start_match and end_match):
            continue
        try:
            start, end = _date(start_match.group(1)), _date(end_match.group(1))
        except ValueError:
            continue
        title = lines[i - 1]
        listing.add(title, start, end, link=links.get(title), tag='gallery', seen=seen)
    if not listing.publish():
        logging.warning("SOMArts: no exhibitions found; existing data kept.")
