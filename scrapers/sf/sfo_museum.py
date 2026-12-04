"""SFO Museum, San Francisco International Airport: the exhibitions in its terminal galleries.

https://www.sfomuseum.org/exhibitions lists the current exhibitions as cards over two pages (?page=1):
a picture, the title, the run ("Sep 05, 2026 - Aug 22, 2027") and where in the airport it is. Most are
free to see, either before security or after it with a boarding pass. Left out, because they are not
dated shows in a gallery:
- the ones that run "Continuous" (permanent displays and Kids' Spot play areas);
- the ones in the Aviation Museum & Library, which is a history collection rather than an art gallery
  (Destination: San Francisco, the airline travel posters, the endurance engines, the Nut Tree models).
"""
import logging
import re
from urllib.parse import urljoin

from date_parsing import parse_date_text
from processing import region_today
from scrapers.tor._common import publish
from utils import fetch_and_parse

LIST_URL = 'https://www.sfomuseum.org/exhibitions'
VENUE = 'SFO Museum'
_MAX_PAGES = 4
_RANGE = re.compile(r'^[A-Z][a-z]{2} \d{1,2}, \d{4} - [A-Z][a-z]{2} \d{1,2}, \d{4}$')


def _text(node):
    return ' '.join(node.get_text(' ').split())


def _cards(soup):
    """Yield (title, dates text, place lines, link, picture) for each card on one page of the list."""
    for card in soup.select('.view-exhibition-grid .item-wrapper'):
        link = card.find('a', href=True)
        title = card.select_one('.list-item .text-lg')
        details = [_text(d) for d in card.select('.grid-item--hover-wrapper .text-xxs div, .grid-item--hover-wrapper .text-2xs div')]
        if link is None or title is None or not details:
            continue
        picture = card.select_one('.list-item img[src]')
        yield _text(title), details[0], details[1:], link['href'], picture['src'] if picture else None


def _wanted(title, dates, place):
    """True for a dated show in a terminal gallery, not a Kids' Spot, a continuous display or an aviation-library one."""
    if not _RANGE.match(dates) or re.match(r"kids[’']? spot", title, re.I):
        return False
    return 'aviation museum' not in ' '.join(place).lower()


def scrape_sfo_museum(env='prod', region='sf'):
    """Scrape and process the dated exhibitions in the SFO Museum's terminal galleries."""
    today = region_today(region)
    seen = set()
    stored = pages = 0
    for number in range(_MAX_PAGES):
        soup = fetch_and_parse(LIST_URL if number == 0 else f'{LIST_URL}?page={number}')
        if soup is None:
            logging.warning(f"SFO Museum: could not fetch page {number + 1} of the list; existing data kept.")
            break
        cards = list(_cards(soup))
        if not cards:
            break
        pages += 1
        for title, dates, place, href, picture in cards:
            if not _wanted(title, dates, place):
                continue
            start, end = parse_date_text(dates, today)
            if not (start or end):
                logging.warning(f"SFO Museum: no readable dates for {title!r}")
                continue
            where = ', '.join(place[:2])
            stored += publish(env, region, VENUE, title, start, end, urljoin(LIST_URL, href), tag='museum',
                              description=f"At San Francisco International Airport: {where}." if where else None,
                              seen=seen, image=urljoin(LIST_URL, picture) if picture else None)
    if pages and not stored:
        logging.warning("SFO Museum: no dated exhibitions found; existing data kept.")
