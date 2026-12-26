from utils import fetch_and_parse
from date_parsing import parse_date_text
from scrapers.tor._common import Listing, page_lines
from processing import region_today
import logging
import re

PAGE_URL = 'https://www.gallerytpw.ca/current-upcoming'
# "January 6 - February 20, 2027", or within one month "January 6-30, 2027"
_RANGE_RE = re.compile(r'^[A-Z][a-z]+ \d{1,2}(?:(?:, \d{4})? [-–] [A-Z][a-z]+ |\s*[-–]\s*)\d{1,2}, \d{4}$')
# Lines that open or close a block rather than belong to a title
_MARKERS = {'current', 'upcoming', 'learn more', 'in the td vitrine'}


def _fix_year(start, end, today):
    """The page lists only current and upcoming programs, but has printed last year for one opening in January
    ("January 6-30, 2026" for 2027). Move a run on a year only when that puts it on now or about to open, so a
    show that has just ended and is still listed stays ended."""
    if start and end and end < today:
        try:
            later = start.replace(year=start.year + 1), end.replace(year=end.year + 1)
        except ValueError:
            return start, end
        if (later[0] - today).days <= 60 and later[1] >= today:
            return later
    return start, end


def scrape_gallery_tpw(env='prod', region='tor'):
    """Scrape and process the current and upcoming programs at Gallery TPW."""
    today = region_today(region)
    soup = fetch_and_parse(PAGE_URL)
    if soup is None:
        logging.warning("Gallery TPW: could not fetch the current and upcoming page; existing data kept.")
        return
    lines = page_lines(soup)
    listing = Listing(env, region, 'Gallery TPW', soup, PAGE_URL)
    block = []
    for line in lines:
        if line.lower() in _MARKERS:
            block = []
            continue
        if not _RANGE_RE.match(line):
            block.append(line)
            continue
        # A block is the lines since the last marker: a title, or a series/biennial heading
        # followed by the exhibition title and then the artists' names.
        if block:
            name = block[0] if len(block) < 3 else f'{block[0]}: {block[1]}'
            start_date, end_date = _fix_year(*parse_date_text(line, today), today)
            listing.add(name, start_date, end_date, tag='gallery')
        block = []
    found = listing.publish()
    if not found:
        logging.warning("Gallery TPW: no programs found; existing data kept.")
