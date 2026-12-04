from utils import fetch_and_parse
from scrapers.tor._common import Listing, page_lines
from scrapers.la._gallery import dated_headings
from processing import region_today
import logging

EXHIBITIONS_URL = 'https://theautry.org/exhibitions'
VENUE = 'Autry Museum of the American West'
# "On View" and "Upcoming Exhibitions" list each show as its title, then "May 30, 2026 - January 31, 2027".
# The permanent galleries say "Ongoing" and are skipped.
STOPS = ('Ongoing', 'On View', 'Upcoming Exhibitions', 'Exhibitions')


def scrape_autry_museum(env='prod', region='la'):
    """Scrape and process the exhibitions on view and coming up at the Autry Museum of the American West."""
    today = region_today(region)
    soup = fetch_and_parse(EXHIBITIONS_URL)
    if soup is None:
        logging.warning("Autry Museum: could not fetch the exhibitions page; existing data kept.")
        return
    lines = page_lines(soup)
    listing = Listing(env, region, VENUE, soup, EXHIBITIONS_URL)
    seen = set()
    for parts, start, end, _ in dated_headings(lines, today, stops=STOPS, limit=1):
        if parts:
            listing.add(parts[0], start, end, tag='museum', seen=seen)
    if not listing.publish():
        logging.warning("Autry Museum: no exhibitions found; existing data kept.")
