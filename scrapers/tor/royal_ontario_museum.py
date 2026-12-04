from utils import fetch_and_parse
from date_parsing import parse_date_text
from scrapers.tor._common import Listing, page_lines
from processing import region_today
import logging
import re

EXHIBITIONS_URL = 'https://www.rom.on.ca/whats-on/exhibitions'
VENUE = 'Royal Ontario Museum'
# Each show is a label ("Exhibition" or "Installation"), its title, a subtitle, then "Until January 03, 2027" or
# "Opens December 19, 2026". The permanent installations (Cloudscape, Bethlehem Bride) have no date and are skipped,
# and so is "Opens April 2027" (no day). The page lists the upcoming shows twice.
# The ROM is also a natural-history and science museum; its cards carry no category, so shows about these are left
# out by their title (a new science show with other wording will still come through).
_NATURAL_HISTORY = re.compile(r'dinosaur|fossil|\bminerals?\b|crawford lake|\bbats?\b|\binsects?\b|\braptors?\b|\bgems?\b|'
                              r'\bmeteorite|\bevolution\b|\bbirds?\b|\bmammals?\b', re.IGNORECASE)
_LABELS = ('Exhibition', 'Featured exhibition', 'Installation', 'Online exhibition')
_UNTIL_RE = re.compile(r'^Until\s+([A-Z][a-z]+ \d{1,2}, \d{4})$')
_OPENS_RE = re.compile(r'^Opens\s+([A-Z][a-z]+ \d{1,2}, \d{4})$')


def scrape_royal_ontario_museum(env='prod', region='tor'):
    """Scrape and process the dated exhibitions and installations at the Royal Ontario Museum."""
    today = region_today(region)
    soup = fetch_and_parse(EXHIBITIONS_URL)
    if soup is None:
        logging.warning("Royal Ontario Museum: could not fetch the exhibitions page; existing data kept.")
        return
    lines = page_lines(soup)
    listing = Listing(env, region, VENUE, soup, EXHIBITIONS_URL)
    seen = set()
    for i, line in enumerate(lines):
        if line not in _LABELS:
            continue
        block = []
        for nxt in lines[i + 1:i + 5]:
            if nxt in _LABELS or nxt in ('Upcoming Exhibitions', 'Online Exhibitions'):
                break
            block.append(nxt)
        dated = next((b for b in block if _UNTIL_RE.match(b) or _OPENS_RE.match(b)), None)
        if not dated:
            continue
        title = [b for b in block[:block.index(dated)] if b]
        if not title:
            continue
        until, opens = _UNTIL_RE.match(dated), _OPENS_RE.match(dated)
        if opens:
            start, end = parse_date_text(opens.group(1), today)[0], None
        else:
            start, end = None, parse_date_text(until.group(1), today)[0]
        name = ': '.join(title[:2])
        if not _NATURAL_HISTORY.search(name):
            listing.add(name, start, end, tag='museum', seen=seen)
    if not listing.publish():
        logging.warning("Royal Ontario Museum: no exhibitions found; existing data kept.")
