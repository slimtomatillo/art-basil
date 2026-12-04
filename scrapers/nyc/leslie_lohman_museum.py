from utils import fetch_and_parse
from scrapers.tor._common import Listing, page_lines
from scrapers.la._gallery import dated_headings
from processing import region_today
import logging

EXHIBITIONS_URL = 'https://www.leslielohman.org/exhibitions'
VENUE = 'Leslie-Lohman Museum of Art'
# Each show is a status ("ON VIEW" or "PAST"), its title, then "Nov 18, 2026 - Jan 03, 2027" and "more". The page
# lists every show twice, and the past ones are dropped on publishing.
STOPS = ('ON VIEW', 'PAST', 'UPCOMING', 'ALL', 'more', 'Exhibitions')


def scrape_leslie_lohman_museum(env='prod', region='nyc'):
    """Scrape and process the exhibitions at the Leslie-Lohman Museum of Art, the museum of LGBTQ+ art."""
    today = region_today(region)
    soup = fetch_and_parse(EXHIBITIONS_URL)
    if soup is None:
        logging.warning("Leslie-Lohman Museum: could not fetch the exhibitions page; existing data kept.")
        return
    lines = page_lines(soup)
    listing = Listing(env, region, VENUE, soup, EXHIBITIONS_URL)
    seen = set()
    for parts, start, end, _ in dated_headings(lines, today, stops=STOPS, limit=1):
        if parts:
            listing.add(parts[0], start, end, tag='museum', extra_tags=['queer'], seen=seen)
    if not listing.publish():
        logging.warning("Leslie-Lohman Museum: no exhibitions found; existing data kept.")
