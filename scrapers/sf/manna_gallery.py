from utils import fetch_and_parse
from images import image_in_card, plausible_image_url, secure_image_url
from processing import process_event, derive_phase, region_today
from date_parsing import parse_date_text
import datetime as dt
from datetime import timezone
import logging
import re
from urllib.parse import unquote, urljoin

BASE_URL = 'https://mannagallery.com'
# The "current" page lives at /current-1 (the /current path is a 404)
PAGES = (
    (BASE_URL + '/current-1', 'Manna Gallery presents'),
    (BASE_URL + '/upcoming', 'Upcoming show'),
)
# A line that is a run: it opens with a month and day and has a dash (the site uses both hyphens and en dashes)
_DATES_RE = re.compile(r'^(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?\s+\d{1,2}.*[-–—]')
_MAX_DESCRIPTION = 400


def _picture_by_artist(soup, artist, page_url):
    """The picture whose file is named for the artist ("Elena Godina-Leucadendron.jpg"), or None."""
    for img in soup.find_all('img'):
        src = (img.get('data-srclazy') or img.get('src') or '').strip()
        if artist.lower() in unquote(src).lower():
            url = urljoin(page_url, src)
            if plausible_image_url(url):
                return secure_image_url(url)
    return None


def read_shows(lines, marker):
    """[(name, date_line, description)] for the shows on a page. A page with several solo shows repeats, for each,
    the marker, the title, a paragraph about it and later "title, artist, run"; a page with one show has the
    marker, the title, the artists or blurb and the run."""
    titles = [i + 1 for i, l in enumerate(lines[:-1]) if l.lower() == marker.lower()]
    named = {lines[i].lower(): i for i in titles}
    dated = [i for i, l in enumerate(lines) if _DATES_RE.match(l)]
    shows = []
    for i in dated:
        # a title directly under the marker is the one-show layout, not this one
        if i >= 3 and lines[i - 2].lower() in named and lines[i - 3].lower() != marker.lower():
            title, artist = lines[i - 2], lines[i - 1]
            at = named[title.lower()]
            about = lines[at + 1] if at + 1 < len(lines) and len(lines[at + 1]) > 80 else ''
            description = (title + about)[:_MAX_DESCRIPTION] if about else None
            shows.append((f'{artist}: {title}', lines[i], description))
    if shows or not (titles and dated):
        return shows
    at = titles[0]
    extra = [l for l in lines[at + 1:at + 11] if l != lines[dated[0]] and not l.lower().startswith(('home', 'manna gallery', 'artist bios'))]
    return [(lines[at], lines[dated[0]], ' '.join(extra)[:_MAX_DESCRIPTION] or None)]


def scrape_manna_gallery(env='prod', region='sf'):
    """Scrape and process the current and upcoming shows of Manna Gallery."""

    today = region_today(region)
    found = 0
    for url, marker in PAGES:
        soup = fetch_and_parse(url)
        if soup is None:
            logging.warning(f"Manna Gallery: could not fetch {url}; existing data kept.")
            continue
        lines = [l.strip() for l in soup.get_text('\n').split('\n') if l.strip()]
        shows = read_shows(lines, marker)
        if not shows:
            logging.warning(f"Manna Gallery: could not read a show from {url}")
        for name, date_line, description in shows:
            start_date, end_date = parse_date_text(date_line, today)
            if not (start_date and end_date):
                logging.warning(f"Manna Gallery: no readable dates for {name!r}")
                continue
            phase = derive_phase(start_date, end_date, today) or 'current'

            event_details = {
                'name': name,
                'venue': 'Manna Gallery',
                'description': description,
                'tags': ['exhibition'] + [phase] + ['gallery'],
                'phase': phase,
                'dates': {'start': start_date, 'end': end_date},
                'ongoing': False,
                'links': [{'link': url, 'description': 'Event Page'}],
                'last_updated': dt.datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S"),
            }
            image = image_in_card(soup, name.split(': ', 1)[-1], url, check_size=False)
            if not image and ': ' in name:
                image = _picture_by_artist(soup, name.split(': ', 1)[0], url)
            if image:
                event_details['links'].append({'link': image, 'description': 'Image'})
            found += 1
            if env == 'dev':
                logging.info(f"Event found: {name} ({phase}, {start_date} - {end_date}) at {event_details['venue']}")
            if env == 'prod':
                process_event(event_details, region)

    if not found:
        logging.warning("Manna Gallery: no exhibitions found; existing data kept.")
