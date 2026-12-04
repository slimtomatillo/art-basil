from utils import fetch_and_parse
from scrapers.tor._common import Listing, page_lines
from scrapers.la._gallery import dated_headings
from processing import region_today
import logging

EXHIBITIONS_URL = 'https://www.academymuseum.org/exhibitions/current'
VENUE = 'Academy Museum of Motion Pictures'
# Each show is its title, then "September 26, 2026–July 25, 2027"; the permanent displays say "Ongoing" and
# are skipped. The page lists every show twice (a grid and a list), and a few have a second title line
# ("The Godfather" / "Photo Experience"). "Closing Soon" and "Ongoing" end a title.
STOPS = ('Closing Soon', 'Ongoing', 'Current', 'Upcoming', 'Past', 'Exhibitions')


def scrape_academy_museum(env='prod', region='la'):
    """Scrape and process the exhibitions on view at the Academy Museum of Motion Pictures."""
    today = region_today(region)
    soup = fetch_and_parse(EXHIBITIONS_URL)
    if soup is None:
        logging.warning("Academy Museum: could not fetch the exhibitions page; existing data kept.")
        return
    lines = page_lines(soup)
    listing = Listing(env, region, VENUE, soup, EXHIBITIONS_URL)
    seen = set()
    for parts, start, end, _ in dated_headings(lines, today, stops=STOPS, limit=2):
        name = ': '.join(parts)
        if parts:
            listing.add(name, start, end, tag='museum', seen=seen)
    if not listing.publish():
        logging.warning("Academy Museum: no exhibitions found; existing data kept.")
