from utils import fetch_and_parse
from scrapers.tor._common import Listing, page_lines
from scrapers.la._gallery import dated_headings
from processing import region_today
import logging

PAGE_URL = 'https://aspacegallery.org/current-programming/'
VENUE = 'A Space Gallery'
# Each show is its title, the artist, the space ("A Space Main Gallery, A Space Windows"), then its run.
STOPS = ('Current Programming', 'Programming:', 'Virtual')


def scrape_a_space_gallery(env='prod', region='tor'):
    """Scrape and process the current exhibitions at A Space Gallery."""
    today = region_today(region)
    soup = fetch_and_parse(PAGE_URL)
    if soup is None:
        logging.warning("A Space Gallery: could not fetch the programming page; existing data kept.")
        return
    lines = page_lines(soup)
    listing = Listing(env, region, VENUE, soup, PAGE_URL)
    seen = set()
    for parts, start, end, _ in dated_headings(lines, today, stops=STOPS, limit=3):
        parts = [p for p in parts if not p.startswith('A Space ')]
        if parts:
            listing.add(': '.join(parts[:2]), start, end, tag='gallery', seen=seen)
    if not listing.publish():
        logging.warning("A Space Gallery: no exhibitions found; existing data kept.")
