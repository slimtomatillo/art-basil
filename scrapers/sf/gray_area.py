"""Gray Area, 2665 Mission St, San Francisco: the exhibitions on its gallery page.

https://grayarea.org/visit/gallery/ lists the show on view and what is next as cards: a picture,
a small label ("Gallery Spotlight", "Exhibition"), the title, and the dates in a last line
("November 1, 2026 – January 10, 2027"), linking to the show's own page. The same page lists every
past show, which are dropped as past. "Machine Vitrine" pieces (a small display case in the lobby)
carry no dates and link to one shared page, so they cannot be placed and are skipped. The show's
page has a long description; its first paragraph is used. grayarea.org refuses pictures requested
from another site (403 hotlink protection), so they are served through the image proxy
(`images.resized_image_url`), which also shrinks them.

Machine Vitrine (https://grayarea.org/initiative/machine-vitrine/) is an ongoing screening program on a
100-inch vertical monitor in the Grand Theater lobby: one video or simulation at a time, with no dates,
swapped irregularly. The page's "Now Showing" piece is published as an ongoing show (no dates); one that
has moved to "Previously On View" is marked past. The gallery page's Machine Vitrine cards are skipped
(no dates there).
"""
import datetime as dt
import logging
import re
from datetime import timezone

from date_parsing import parse_date_text
from config import DB_FILES
from images import resized_image_url
from processing import process_event, region_today, set_phase
from scrapers.tor._common import publish
from utils import fetch_and_parse, load_db, save_db

PAGE_URL = 'https://grayarea.org/visit/gallery/'
VITRINE_URL = 'https://grayarea.org/initiative/machine-vitrine/'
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
    scrape_machine_vitrine(env, region)


_VITRINE_INTRO = ("Part of Machine Vitrine, Gray Area's ongoing screening program on the lobby's 100-inch "
                  "vertical monitor. ")


def _now_showing(soup):
    """(artist, title, anchor, image, text paragraphs) of the piece under "Now Showing:", or None."""
    heading = next((h for h in soup.find_all('h2') if h.get_text().strip().lower().startswith('now showing')), None)
    section = heading.find_parent('section') if heading else None
    for section in (section.find_next_siblings('section') if section else []):
        other = section.find('h2')
        if other and 'previously' in other.get_text().lower():
            return None
        title = section.find('h3', id=True)
        if title is None:
            continue
        byline = title.find_next('p')
        artist = byline.find('strong') if byline else None
        picture = section.find('img', src=True)
        paragraphs = [' '.join(p.get_text().split()) for p in byline.find_next_siblings('p')] if byline else []
        return (' '.join(artist.get_text().split()) if artist else None, ' '.join(title.get_text().split()),
                title['id'], picture['src'] if picture else None, [p for p in paragraphs if p])
    return None


def scrape_machine_vitrine(env='prod', region='sf'):
    """Publish the piece now showing on the lobby monitor as an ongoing show, and mark earlier ones past."""
    soup = fetch_and_parse(VITRINE_URL)
    piece = _now_showing(soup) if soup else None
    if piece is None:
        logging.warning("Gray Area: no Machine Vitrine piece found under Now Showing; existing data kept.")
        return
    artist, title, anchor, image, paragraphs = piece
    name = f'{artist}: {title}' if artist else title
    description = _VITRINE_INTRO + ' '.join(paragraphs)
    if len(description) > _MAX_DESCRIPTION:
        description = description[:_MAX_DESCRIPTION].rsplit(' ', 1)[0] + '…'
    link = f'{VITRINE_URL}#{anchor}'
    event_details = {
        'name': name, 'venue': VENUE, 'description': description,
        'tags': ['exhibition', 'current', 'gallery', 'new-media'], 'phase': 'current',   # new-media: the whole program is screen-based work
        'dates': {'start': None, 'end': None}, 'ongoing': True,
        'links': [{'link': link, 'description': 'Event Page'}],
        'last_updated': dt.datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S"),
    }
    if image:
        event_details['links'].append({'link': resized_image_url(image), 'description': 'Image'})
    if env == 'dev':
        logging.info(f"Event found: {name} (ongoing) at {VENUE}")
        return
    process_event(event_details, region)
    _retire_earlier_pieces(region, link)


def _retire_earlier_pieces(region, current_link):
    """Mark any other Machine Vitrine piece still shown as current as past: the monitor shows one at a time."""
    db = load_db(DB_FILES[region])
    changed = False
    for event in db.get(VENUE, {}).values():
        links = [l.get('link') for l in event.get('links', []) if l.get('description') == 'Event Page']
        if event.get('phase') == 'current' and any((l or '').startswith(VITRINE_URL) and l != current_link for l in links):
            set_phase(event, 'past')
            changed = True
    if changed:
        save_db(db, region)
