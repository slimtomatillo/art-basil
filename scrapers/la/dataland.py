from utils import fetch_and_parse
from date_parsing import parse_date_text
from scrapers.tor._common import Listing, page_lines
from processing import region_today
import logging
import re

EXHIBITIONS_URL = 'https://dataland.art/exhibitions'
VENUE = 'Dataland'
# The page says "On View", then "Through January 31, 2027", then the artwork names in lower case, then the
# exhibition's title ("Machine Dreams: Rainforest"), which is a link to the show.
_THROUGH_RE = re.compile(r'^Through\s+\w+\s+\d', re.I)


def scrape_dataland(env='prod', region='la'):
    """Scrape and process the exhibition on view at Dataland, the AI arts museum at The Grand LA."""
    today = region_today(region)
    soup = fetch_and_parse(EXHIBITIONS_URL)
    if soup is None:
        logging.warning("Dataland: could not fetch the exhibitions page; existing data kept.")
        return
    lines = page_lines(soup)
    listing = Listing(env, region, VENUE, soup, EXHIBITIONS_URL)
    for i, line in enumerate(lines):
        if not _THROUGH_RE.match(line):
            continue
        start, end = parse_date_text(line, today)
        link = next((a for a in soup.find_all('a', href=True)
                     if a['href'].startswith('/exhibitions/') and a.get_text(strip=True)
                     and a.get_text(strip=True).lower() != 'on view now'), None)
        if link:
            url = 'https://dataland.art' + link['href']
            listing.add(link.get_text(' ', strip=True), start, end, link=url, tag='museum', extra_tags=['new-media'])
        break
    if not listing.publish():
        logging.warning("Dataland: no exhibition found; existing data kept.")
