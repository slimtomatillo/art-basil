"""Catharine Clark Gallery, 248 Utah St, San Francisco: its current and upcoming exhibitions.

https://www.cclarkgallery.com/exhibitions/ is an Artlogic list: each show is a title ("Julie Heffernan: Nature Morte"),
which gallery it is in (North or South, in its page address) and its run ("November 14, 2026 - January 2, 2027"). The two spaces share one address.
"""
import logging

from date_parsing import parse_date_text
from processing import region_today
from scrapers.sf._artlogic import artlogic_items
from scrapers.tor._common import Listing
from utils import fetch_and_parse

EXHIBITIONS_URL = 'https://www.cclarkgallery.com/exhibitions/'
VENUE = 'Catharine Clark Gallery'


def scrape_catharine_clark_gallery(env='prod', region='sf'):
    """Scrape and process the current and upcoming exhibitions at Catharine Clark Gallery."""
    today = region_today(region)
    soup = fetch_and_parse(EXHIBITIONS_URL)
    if soup is None:
        logging.warning("Catharine Clark: could not fetch the exhibitions page; existing data kept.")
        return
    listing = Listing(env, region, VENUE, soup, EXHIBITIONS_URL)
    seen = set()
    for item in artlogic_items(soup, EXHIBITIONS_URL):
        start, end = parse_date_text(item['date_text'], today)
        if start or end:
            listing.add(item['name'], start, end, link=item['link'], tag='gallery', seen=seen)
    if not listing.publish():
        logging.warning("Catharine Clark: no exhibitions found; existing data kept.")
