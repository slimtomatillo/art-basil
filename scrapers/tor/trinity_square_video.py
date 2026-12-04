from utils import fetch_and_parse
from scrapers.tor._common import Listing, page_lines
from processing import region_today
import datetime as dt
import logging
import re

EXHIBITIONS_URL = 'https://trinitysquarevideo.com/trinity-square-video-exhibitions/'
VENUE = 'Trinity Square Video'
# Each show is its title, then its run over two lines: "November 14, 2026 12:00 pm-" and "January 16, 2027 5:00 pm".
_START_RE = re.compile(r'^([A-Z][a-z]+ \d{1,2}, \d{4}) \d{1,2}:\d{2} [ap]m\s*-$')
_END_RE = re.compile(r'^([A-Z][a-z]+ \d{1,2}, \d{4}) \d{1,2}:\d{2} [ap]m$')


def _date(text):
    return dt.datetime.strptime(text, '%B %d, %Y').date()


def scrape_trinity_square_video(env='prod', region='tor'):
    """Scrape and process the current and recent exhibitions at Trinity Square Video."""
    region_today(region)
    soup = fetch_and_parse(EXHIBITIONS_URL)
    if soup is None:
        logging.warning("Trinity Square Video: could not fetch the exhibitions page; existing data kept.")
        return
    lines = page_lines(soup)
    listing = Listing(env, region, VENUE, soup, EXHIBITIONS_URL)
    seen = set()
    for i in range(1, len(lines) - 1):
        start_match, end_match = _START_RE.match(lines[i]), _END_RE.match(lines[i + 1])
        if start_match and end_match:
            try:
                start, end = _date(start_match.group(1)), _date(end_match.group(1))
            except ValueError:
                continue
            listing.add(lines[i - 1], start, end, tag='gallery', seen=seen)
    if not listing.publish():
        logging.warning("Trinity Square Video: no exhibitions found; existing data kept.")
