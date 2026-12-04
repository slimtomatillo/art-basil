from utils import fetch_and_parse
from scrapers.sf._artlogic import artlogic_items, parse_day_first_range
from scrapers.tor._common import Listing
from processing import region_today
import logging

EXHIBITIONS_URL = 'https://www.artonistanbul.com/exhibitions/'
VENUE = 'Art On Istanbul'


def _title(item):
    """The list gives a show's title and, on a second line, the artist ("Palimpsest" / "Ümit Turgay Durgun").
    A solo show reads "Artist: Title"; a group show keeps its title, since its line is a long list of names."""
    name, who = item['name'], (item['description'] or '').strip()
    if who and ',' not in who and ' - ' not in who and 'group' not in who.lower() and len(who) <= 50 \
            and who.lower() != name.lower():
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
