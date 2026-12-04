from utils import fetch_and_parse
from scrapers.sf._artlogic import artlogic_items, parse_day_first_range
from scrapers.tor._common import Listing
from processing import region_today
import logging
import re

EXHIBITIONS_URL = 'https://www.artonistanbul.com/exhibitions/'
VENUE = 'Art On Istanbul'
# Typos in the gallery's own titles, put right as they are read (the gallery prints "EXHIBITON" once)
TYPOS = {'Exhibiton': 'Exhibition'}


def _fold(text):
    """Lower case for comparing; the dotted capital İ is turned into a plain i first, which would otherwise
    leave a stray combining dot."""
    return text.replace('İ', 'i').lower()


def _case(text):
    """The gallery sometimes prints a title in capitals ("NOTHING LEFT UNBROKEN"); turn those into Title Case.
    A title with any lower-case letter ("ID.exe / the human patch") is left as written."""
    if not text.isupper():
        return text
    return re.sub(r"(?<![\w'’])(\w)([\w'’]*)", lambda m: m.group(1) + _fold(m.group(2)), text)


def _title(item):
    """The list gives a show's title and, on a second line, the artist ("Palimpsest" / "Ümit Turgay Durgun").
    A solo show reads "Artist: Title"; a group show keeps its title, since its line is a long list of names;
    so does a show whose title already names the artist."""
    name, who = _case(item['name']), (item['description'] or '').strip()
    for wrong, right in TYPOS.items():
        name = name.replace(wrong, right)
    if who and ',' not in who and ' - ' not in who and 'group' not in who.lower() and len(who) <= 50 \
            and _fold(who) not in _fold(name):
        return f"{who}: {name}"
    return name


def scrape_art_on_istanbul(env='prod', region='ist'):
    """Scrape and process the current, upcoming and recent exhibitions at Art On Istanbul (Beyoğlu)."""
    region_today(region)
    soup = fetch_and_parse(EXHIBITIONS_URL)
    if soup is None:
        logging.warning("Art On Istanbul: could not fetch the exhibitions page; existing data kept.")
        return
    listing = Listing(env, region, VENUE, soup, EXHIBITIONS_URL)
    seen = set()
    for item in artlogic_items(soup, EXHIBITIONS_URL):
        start, end = parse_day_first_range(item['date_text'])
        if start or end:
            listing.add(_title(item), start, end, link=item['link'], tag='gallery', seen=seen)
    if not listing.publish():
        logging.warning("Art On Istanbul: no exhibitions found; existing data kept.")
