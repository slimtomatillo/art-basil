from utils import fetch_and_parse
from scrapers.tor._common import Listing, page_lines
from scrapers.la._gallery import date_label
from processing import region_today
import logging
import re

CURRENT_URL = 'https://greyartmuseum.nyu.edu/exhibitions'
UPCOMING_URL = 'https://greyartmuseum.nyu.edu/exhibitions/upcoming'
VENUE = 'Grey Art Museum'
# Each show is its dates ("September 9, 2026—January 30, 2027"), then its title (sometimes printed "by Title").


def _scrape_page(env, region, url, today):
    soup = fetch_and_parse(url)
    if soup is None:
        logging.warning(f"Grey Art Museum: could not fetch {url}")
        return 0
    lines = page_lines(soup)
    listing = Listing(env, region, VENUE, soup, url)
    seen = set()
    for i, line in enumerate(lines[:-1]):
        label = date_label(line, today)
        if label:
            title = re.sub(r'^by\s+', '', lines[i + 1])
            if title and not date_label(title, today) and title != VENUE:
                listing.add(title, label[0], label[1], tag='museum', seen=seen)
    return listing.publish()


def scrape_grey_art_museum(env='prod', region='nyc'):
    """Scrape and process the current and upcoming exhibitions at NYU's Grey Art Museum."""
    today = region_today(region)
    stored = sum(_scrape_page(env, region, url, today) for url in (CURRENT_URL, UPCOMING_URL))
    if not stored:
        logging.warning("Grey Art Museum: no exhibitions found; existing data kept.")
