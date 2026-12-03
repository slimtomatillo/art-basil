"""Gray Area, 2665 Mission St, San Francisco: the exhibitions on its gallery page.

https://grayarea.org/visit/gallery/ lists the show on view and what is next as cards: a picture,
a small label ("Gallery Spotlight", "Exhibition"), the title, and the dates in a last line
("November 1, 2026 – January 10, 2027"), linking to the show's own page. The same page lists every
past show, which are dropped as past. "Machine Vitrine" pieces (a small display case in the lobby)
carry no dates and link to one shared page, so they cannot be placed and are skipped. The show's
page has a long description; its first paragraph is used. grayarea.org refuses pictures requested
from another site (403 hotlink protection), so they are served through the image proxy
(`images.resized_image_url`), which also shrinks them.
"""
import logging
import re

from date_parsing import parse_date_text
from images import resized_image_url
from processing import region_today
from scrapers.tor._common import publish
from utils import fetch_and_parse

PAGE_URL = 'https://grayarea.org/visit/gallery/'
VENUE = 'Gray Area'
_MAX_DESCRIPTION = 500
_DATES = re.compile(r'^[A-Z][a-z]+ \d{1,2}(, \d{4})? [–-] ([A-Z][a-z]+ )?\d{1,2}, \d{4}$')


def _title_and_dates(item):
    """(title, dates text) from a card's heading, or (None, None). The title is the bold part, with
    the artist and the work on separate lines ("Ira Greenberg:" / "Protobyte Phylogeny")."""
    heading = item.select_one('.item-title')
    if heading is None:
        return None, None
    dates = None
    for span in heading.find_all('span'):
        text = ' '.join(span.get_text(' ').split())
        if _DATES.match(text):
            dates = text
            span.extract()
    bold = heading.find('b')
    title = ' '.join((bold or heading).get_text(' ').split())
    return title.replace(' :', ':') or None, dates


def _description(url):
    """The show page's first long paragraph, or None."""
    soup = fetch_and_parse(url)
    if soup is None:
        return None
    for p in soup.select('section.body-text p'):
        text = ' '.join(p.get_text().split())
        if len(text) > 120 and 'regular hours' not in text and 'FAQ' not in text:
            return text if len(text) <= _MAX_DESCRIPTION else text[:_MAX_DESCRIPTION].rsplit(' ', 1)[0] + '…'
    return None


def scrape_gray_area(env='prod', region='sf'):
    """Scrape and process the exhibitions listed on Gray Area's gallery page."""
    today = region_today(region)
    soup = fetch_and_parse(PAGE_URL)
    if soup is None:
        logging.warning("Gray Area: could not fetch the gallery page; existing data kept.")
        return
    found = 0
    seen = set()
    for item in soup.select('section.featured-items .item'):
        link = item.select_one('a.item-link[href]')
        title, dates_text = _title_and_dates(item)
        if link is None or not title or not dates_text:
            continue
        start_date, end_date = parse_date_text(dates_text, today)
        if not (start_date or end_date):
            logging.warning(f"Gray Area: no readable dates for {title!r}")
            continue
        picture = re.search(r'url\(([^)]+)\)', item.select_one('.image')['style']) if item.select_one('.image[style]') else None
        found += publish(env, region, VENUE, title, start_date, end_date, link['href'],
                         tag='gallery', description=_description(link['href']), seen=seen,
                         image=resized_image_url(picture.group(1)) if picture else None)
    if not found:
        logging.warning("Gray Area: no current or upcoming exhibition listed; existing data kept.")
