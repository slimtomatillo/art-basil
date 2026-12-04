from utils import fetch_and_parse
from scrapers.tor._common import Listing, page_lines
from scrapers.la._gallery import dated_headings
from processing import region_today
import logging

CURRENT_URL = 'https://www.lbma.org/exhibitions'
UPCOMING_URL = 'https://www.lbma.org/exhibitions/upcoming'
VENUE = 'Long Beach Museum of Art'
# Each show is its dates ("October 16, 2026—February 28, 2027") and then its title, so the title is the
# line after the date label, not before it.


def _scrape_page(env, region, url, today):
    soup = fetch_and_parse(url)
    if soup is None:
        logging.warning(f"Long Beach Museum of Art: could not fetch {url}")
        return 0
    lines = page_lines(soup)
    listing = Listing(env, region, VENUE, soup, url)
    seen = set()
    for _parts, start, end, i in dated_headings(lines, today, limit=0):
        title = lines[i + 1] if i + 1 < len(lines) else ''
        # the line after the last show is the address block
        if title and not title.startswith('LBMA') and ', CA' not in title:
            listing.add(title, start, end, tag='museum', seen=seen)
    return listing.publish()


def scrape_long_beach_museum_of_art(env='prod', region='la'):
    """Scrape and process the current and upcoming exhibitions at the Long Beach Museum of Art."""
    today = region_today(region)
    stored = sum(_scrape_page(env, region, url, today) for url in (CURRENT_URL, UPCOMING_URL))
    if not stored:
        logging.warning("Long Beach Museum of Art: no exhibitions found; existing data kept.")
