from utils import fetch_and_parse
from scrapers.tor._common import Listing, page_lines
from scrapers.la._gallery import date_label
from processing import region_today
import logging

EXHIBITIONS_URL = 'https://www.socratessculpturepark.org/exhibitions/'
VENUE = 'Socrates Sculpture Park'
# Under "On View" each show is its dates ("May 11, 2026 – April 30, 2027"), its title, then the artists; the
# past shows further down are dropped on publishing.


def scrape_socrates_sculpture_park(env='prod', region='nyc'):
    """Scrape and process the exhibitions on view at Socrates Sculpture Park in Long Island City."""
    today = region_today(region)
    soup = fetch_and_parse(EXHIBITIONS_URL)
    if soup is None:
        logging.warning("Socrates Sculpture Park: could not fetch the exhibitions page; existing data kept.")
        return
    lines = page_lines(soup)
    listing = Listing(env, region, VENUE, soup, EXHIBITIONS_URL)
    seen = set()
    for i, line in enumerate(lines[:-1]):
        label = date_label(line, today)
        if label and not date_label(lines[i + 1], today):
            listing.add(lines[i + 1], label[0], label[1], tag='museum', seen=seen)
    if not listing.publish():
        logging.warning("Socrates Sculpture Park: no exhibitions found; existing data kept.")
