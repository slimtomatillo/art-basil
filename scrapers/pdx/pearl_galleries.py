"""Three Pearl District galleries whose current show is a headline and a run, not a list of cards.

- Waterstone Gallery (124 NW 9th Ave): the home page gives the title and, two lines on, "December 2 - January 31".
  Its exhibitions page, which also lists what is next, is drawn by script, so only the current show is read.
- Laura Vincent Design & Gallery (824 NW Davis St): the home page gives the title and, on the next line,
  "december 3 - January 20, 2027"; the exhibitions page (Artlogic) lists the other shows.
- Gallery 114 (1100 NW Glisan St), an artists' cooperative: /current-exhibition gives the title under the "Current
  Exhibition" heading and a sentence "From December 3rd to January 2nd, ...".

Most of these runs are printed without a year. A finished show that a gallery leaves up would then be read as next
year's, so a run without a year that starts more than two months ahead is ignored.
"""
import datetime as dt
import logging
import re

from date_parsing import parse_date_text
from processing import region_today
from scrapers.sf._artlogic import artlogic_items, parse_day_first_range
from scrapers.tor._common import Listing, page_lines
from utils import fetch_and_parse

WATERSTONE = 'Waterstone Gallery'
WATERSTONE_HOME = 'https://www.waterstonegallery.com/'
WATERSTONE_SHOWS = 'https://www.waterstonegallery.com/exhibitions'
LAURA_VINCENT = 'Laura Vincent Gallery'
LAURA_VINCENT_HOME = 'https://lvdesignandgallery.com/'
LAURA_VINCENT_SHOWS = 'https://lvdesignandgallery.com/exhibitions/'
GALLERY_114 = 'Gallery 114'
GALLERY_114_URL = 'https://www.gallery114.com/current-exhibition'

# Slips in the galleries' own headlines, put right as they are read
TYPOS = {'Be My guest': 'Be My Guest'}
_MONTH = r'(?:January|February|March|April|May|June|July|August|September|October|November|December)'
_RUN = re.compile(rf'^{_MONTH} \d{{1,2}}(, \d{{4}})? ?[-–—] ?({_MONTH} )?\d{{1,2}}(, \d{{4}})?$', re.I)
_FROM_TO = re.compile(rf'^From ({_MONTH} \d{{1,2}})(?:st|nd|rd|th)? to ({_MONTH} \d{{1,2}})(?:st|nd|rd|th)?\b', re.I)
_MAX_AHEAD = dt.timedelta(days=62)


def _run(text, today):
    """(start, end) of a printed run, or (None, None) for one without a year that starts too far ahead to be real."""
    start, end = parse_date_text(text, today)
    if start and not re.search(r'\d{4}', text) and start > today + _MAX_AHEAD:
        return None, None
    return start, end


def _headline(lines, today, title_offset):
    """(title, start, end) of the first line that is a run, the title being `title_offset` lines above it."""
    for i in range(title_offset, len(lines)):
        if _RUN.match(lines[i]):
            title = lines[i - title_offset]
            start, end = _run(lines[i], today)
            if start and end:
                return TYPOS.get(title, title), start, end
    return None


def _finish(listing, venue):
    if not listing.publish():
        logging.warning(f"{venue}: no current or upcoming exhibition found; existing data kept.")


def scrape_waterstone_gallery(env='prod', region='pdx'):
    """Scrape and process the current show at Waterstone Gallery."""
    today = region_today(region)
    soup = fetch_and_parse(WATERSTONE_HOME)
    if soup is None:
        logging.warning("Waterstone Gallery: could not fetch the home page; existing data kept.")
        return
    listing = Listing(env, region, WATERSTONE, soup, WATERSTONE_SHOWS)
    show = _headline(page_lines(soup), today, 2)
    if show:
        listing.add(*show, tag='gallery')
    _finish(listing, WATERSTONE)


def scrape_laura_vincent_gallery(env='prod', region='pdx'):
    """Scrape and process the current and upcoming shows at Laura Vincent Design & Gallery."""
    today = region_today(region)
    home = fetch_and_parse(LAURA_VINCENT_HOME)
    shows = fetch_and_parse(LAURA_VINCENT_SHOWS)
    if home is None and shows is None:
        logging.warning("Laura Vincent Gallery: could not fetch either page; existing data kept.")
        return
    listing = Listing(env, region, LAURA_VINCENT, shows or home, LAURA_VINCENT_SHOWS)
    seen = set()
    headline = _headline(page_lines(home), today, 1) if home else None
    if headline:
        listing.add(*headline, tag='gallery', seen=seen)
    for item in artlogic_items(shows, LAURA_VINCENT_SHOWS) if shows else []:
        start, end = parse_day_first_range(item['date_text'])
        # The headline show also appears here once it is on the list, under the artist's name
        if (start or end) and not (headline and (start, end) == headline[1:]):
            listing.add(item['name'], start, end, link=item['link'], tag='gallery', seen=seen)
    _finish(listing, LAURA_VINCENT)


def scrape_gallery_114(env='prod', region='pdx'):
    """Scrape and process the current show at Gallery 114."""
    today = region_today(region)
    soup = fetch_and_parse(GALLERY_114_URL)
    if soup is None:
        logging.warning("Gallery 114: could not fetch the current exhibition page; existing data kept.")
        return
    listing = Listing(env, region, GALLERY_114, soup, GALLERY_114_URL)
    lines = page_lines(soup)
    for i, line in enumerate(lines):
        match = _FROM_TO.match(line)
        if not match:
            continue
        # The title is the line after the nearest "Current Exhibition" heading above the sentence
        heading = next((j for j in range(i - 1, -1, -1) if lines[j] == 'Current Exhibition'), None)
        start, end = _run(f'{match.group(1)} - {match.group(2)}', today)
        if heading is not None and heading + 1 < i and start and end:
            listing.add(lines[heading + 1], start, end, tag='gallery')
        break
    _finish(listing, GALLERY_114)
