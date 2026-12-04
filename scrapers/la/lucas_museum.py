"""Lucas Museum of Narrative Art, One Lucas Plaza, 3800 S Vermont Ave, Los Angeles (WEBSITE-157). It opened on 22 Sept 2026.

The museum shows its own collection (illustration, comics, murals, photography and the Lucas Archives of film props and
costumes) in thematic galleries, not in dated exhibitions, and its "What's On" page is down for maintenance. So each of a
chosen handful of galleries is listed as an "Ongoing" show, from the day the museum opened.

The galleries and their descriptions are read from the museum's press release on its inaugural exhibitions (a list of
"Name - what is in it"), and each gallery's picture from the Featured Galleries page. A gallery the press release no longer
names is skipped with a warning (the museum may have renamed it); when the museum has a real exhibitions page, read that.
"""
import datetime as dt
import logging

from scrapers.tor._common import publish
from utils import fetch_and_parse

VENUE = 'Lucas Museum of Narrative Art'
PRESS_URL = 'https://lucasmuseum.org/press/inaugural-exhibitions'
GALLERIES_URL = 'https://lucasmuseum.org/teaser'
ARCHIVES_URL = 'https://lucasmuseum.org/explore/lucas-archives'
OPENED = dt.date(2026, 9, 22)

# (the name in the press release's list, the title shown here, the Featured Galleries section that has its picture and
# link, extra tags). Illustration is added where the museum's own text is about illustration and comics.
GALLERIES = (
    ('Comics • Graphic Stories', 'Comics and Graphic Stories', 'comics', ('illustration',)),
    ("Children's stories", "Children's Stories", 'childrens-stories', ('illustration',)),
    ('History', 'History', 'history', ()),
    ('Narrative Forms', 'Narrative Forms', 'fantasy', ()),
    ('Everyday Life', 'Everyday Life', 'community', ()),
    ('Cinema', 'Cinema and the Lucas Archives', None, ()),
)
# Typos in the press release's text
_FIXES = {'Lawerence': 'Lawrence'}


def _normal(name):
    return ' '.join(name.replace('’', "'").split()).lower()


def _press_descriptions(soup):
    """{gallery name: description} from the press release: each is bold text, then " - what is in it" up to a line break."""
    found = {}
    for strong in soup.find_all('strong'):
        tail = strong.next_sibling
        if isinstance(tail, str) and tail.strip().startswith('–'):
            text = ' '.join(tail.strip().lstrip('–').split())
            for wrong, right in _FIXES.items():
                text = text.replace(wrong, right)
            if text:
                found[_normal(strong.get_text(' '))] = text[0].upper() + text[1:].rstrip('.') + '.'
    return found


def _picture(soup, section):
    """The first picture with a full web address in a Featured Galleries section, or None."""
    block = soup.find(id=section) if soup is not None and section else None
    for image in block.find_all('img') if block is not None else ():
        if (image.get('src') or '').startswith('http'):
            return image['src']
    return None


def scrape_lucas_museum(env='prod', region='la'):
    """Scrape and process the Lucas Museum's galleries as ongoing shows."""
    press = fetch_and_parse(PRESS_URL)
    if press is None:
        logging.warning("Lucas Museum: could not fetch the press release listing its galleries; existing data kept.")
        return
    descriptions = _press_descriptions(press)
    galleries = fetch_and_parse(GALLERIES_URL)        # only for pictures: a gallery is still listed without one
    found = 0
    seen = set()
    for press_name, title, section, tags in GALLERIES:
        description = descriptions.get(_normal(press_name))
        if description is None:
            logging.warning(f"Lucas Museum: the press release no longer lists {press_name!r}; skipped.")
            continue
        link = f'{GALLERIES_URL}#{section}' if section else ARCHIVES_URL
        found += publish(env, region, VENUE, title, OPENED, None, link, tag='museum', description=description,
                         seen=seen, extra_tags=tags, image=_picture(galleries, section), ongoing=True)
    if not found:
        logging.warning("Lucas Museum: no galleries found; existing data kept.")
