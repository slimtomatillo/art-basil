import datetime as dt
import json
import numpy as np
import logging
import re
import requests
from bs4 import BeautifulSoup
from config import DB_FILES
import os
import tempfile
import time
from urllib.parse import urlparse, urlencode

import certifi

def convert_nan_to_none(data):
    if isinstance(data, dict):
        return {k: convert_nan_to_none(v) for k, v in data.items()}
    elif isinstance(data, list):
        return [convert_nan_to_none(i) for i in data]
    elif isinstance(data, float) and np.isnan(data):
        return None
    else:
        return data

def load_db(filepath):
    try:
        # Try to read the file first
        with open(filepath, 'r') as file:
            db = json.load(file)
            return convert_nan_to_none(db)
    except FileNotFoundError:
        # File doesn't exist - try to create it
        try:
            os.makedirs(os.path.dirname(filepath), exist_ok=True)
            with open(filepath, 'w') as file:
                json.dump({}, file)
            logging.info(f"Created new database file at {filepath}")
            return {}
        except (OSError, PermissionError) as e:
            logging.warning(f"Could not create database file at {filepath}: {e}")
            return {}
    except json.JSONDecodeError:
        logging.warning(f"Empty or invalid JSON file at {filepath}, returning empty dict")
        return {}

def save_db(db, region):
    # Get the correct file path from DB_FILES using the region
    db_path = DB_FILES[region]

    with open(db_path, 'w') as file:
        json.dump(db, file, indent=4, default=str)

# (connect, read) seconds. Without a timeout a server that accepts the connection
# but never responds hangs the scraper forever, which stalls every scraper after
# it and the CI job's commit step.
REQUEST_TIMEOUT = (10, 30)

# Proxied requests run a real browser on ZenRows' side (js_render), which takes
# 5-20s normally and occasionally much longer; at the plain 30s limit CI runs
# kept losing a page to a read timeout (Cantor, then Huntington). Give them more
# room, and retry once on a timeout or a transient ZenRows error (429 = over its
# concurrency limit, 5xx = their side) since the pages are only fetched daily.
PROXY_TIMEOUT = (10, 90)
PROXY_ATTEMPTS = 2
PROXY_RETRY_DELAY = 5

# A direct request that times out, can't connect or gets a 429 or 5xx is tried once more, and so is a page that comes back
# empty (no title and almost no text: a block or error shell served with 200). The daily run showed venues that read fine
# from a laptop coming back empty from CI in one run and fine the next (WEBSITE-123).
DIRECT_ATTEMPTS = 2
DIRECT_RETRY_DELAY = 3
EMPTY_PAGE_TEXT_CHARS = 100

# What each fetch since the last reset got (url, status, bytes, title, server, seconds), so the log can say what a page
# really was when a scraper then finds nothing (main.py reads it after each scraper).
FETCH_LOG = []
FETCH_LOG_MAX = 20


def reset_fetch_log():
    del FETCH_LOG[:]


def _note_fetch(url, status, size, title, server, seconds):
    if len(FETCH_LOG) < FETCH_LOG_MAX:
        FETCH_LOG.append({'url': url, 'status': status, 'bytes': size, 'title': title, 'server': server, 'seconds': seconds})


def fetch_summary():
    """One line saying what the pages fetched since the last reset were ("https://x/ (200, 1962 bytes, title '', 0.4 s)")."""
    if not FETCH_LOG:
        return 'no page was fetched'
    parts = []
    for f in FETCH_LOG[:4]:
        server = f" {f['server']}" if f['server'] else ''
        parts.append(f"{f['url']} ({f['status']}, {f['bytes']} bytes, title {f['title'][:50]!r}{server}, {f['seconds']:.1f} s)")
    more = len(FETCH_LOG) - 4
    return '; '.join(parts) + (f'; and {more} more' if more > 0 else '')


def _looks_empty(soup):
    title = soup.title.get_text(' ', strip=True) if soup.title else ''
    body = soup.body.get_text(' ', strip=True) if soup.body else ''
    return not title and len(body) < EMPTY_PAGE_TEXT_CHARS


def _direct_get(url, request_headers):
    """GET `url` itself, retrying once on a timeout, a connection error, a 429 or a 5xx."""
    for attempt in range(1, DIRECT_ATTEMPTS + 1):
        try:
            response = requests.get(url, headers=request_headers, timeout=REQUEST_TIMEOUT, verify=verify_for(url))
        except (requests.Timeout, requests.ConnectionError) as e:
            if attempt == DIRECT_ATTEMPTS:
                raise
            logging.warning(f"Request for {url} failed ({type(e).__name__}); retrying.")
        else:
            if response.status_code != 429 and response.status_code < 500 or attempt == DIRECT_ATTEMPTS:
                return response
            logging.warning(f"Request for {url} returned {response.status_code}; retrying.")
        time.sleep(DIRECT_RETRY_DELAY)


# Domains whose own protection blocks GitHub Actions' datacenter IPs outright
# (confirmed by direct testing - see WEBSITE-53), routed through the ZenRows
# proxy instead of a direct request. Each domain maps to only the ZenRows
# params it actually needs, kept as cheap as possible since a "protected"
# (js_render + premium_proxy) request costs 25x a plain one:
#   - bampfa.org (Fastly WAF) blocks on IP/UA reputation alone - no JS
#     challenge - so a premium (residential) proxy IP is enough.
#   - everything else below needs js_render too, confirmed by a live test
#     against the real ZenRows API rather than assumed from how the block
#     merely *looks* from a browser - several of these (Norton Simon,
#     famsf.org, Stanford) initially looked like plain IP/UA blocks and
#     weren't; premium_proxy alone got back "RESP001: could not get
#     content, try enabling javascript rendering" from ZenRows itself.
# A domain not listed here is fetched directly, exactly as before - this is
# deliberately an allowlist, not a blanket "proxy everything", both for cost
# and because most venues' sites have no issue with CI's IP at all.
PROXY_DOMAINS = {
    'bampfa.org': {'premium_proxy': 'true'},
    'www.nortonsimon.org': {'premium_proxy': 'true', 'js_render': 'true'},
    'www.huntington.org': {'premium_proxy': 'true', 'js_render': 'true'},
    'ago.ca': {'premium_proxy': 'true', 'js_render': 'true'},
    # Cantor Arts Center
    'museum.stanford.edu': {'premium_proxy': 'true', 'js_render': 'true'},
    # de Young, Legion of Honor (WEBSITE-68)
    'www.famsf.org': {'premium_proxy': 'true', 'js_render': 'true'},
    # Southern Exposure (WEBSITE-71): 403s GitHub Actions' IPs, fine from a
    # normal connection; a premium proxy IP alone gets through (live-tested).
    'soex.org': {'premium_proxy': 'true'},
    # Marin Civic Center (WEBSITE-81): Cloudflare 403s scripted requests from any connection (a browser
    # is fine). premium_proxy alone was tried first and ZenRows answered 422 in CI (2026-11-05), so this
    # adds js_render (25 credits per request, about 190 a month). That still got ZenRows 422 RESP001 "Could
    # not get content" in CI (2026-11-09, WEBSITE-106) while Armory, Simon Blais and Mills fetched fine in the
    # same run. ZenRows's docs for RESP001 suggest a geolocation, and a county site may refuse a non-US exit
    # IP, so proxy_country=us was added, which fixed it (confirmed in CI 2026-11-09, no extra credits).
    'www.marincounty.gov': {'premium_proxy': 'true', 'js_render': 'true', 'proxy_country': 'us'},
    # Asian Art Museum: began 403ing GitHub Actions' IPs on 2026-10-21 (Cloudflare);
    # still fine from a normal connection. A static WordPress site, so a premium
    # proxy IP without JS rendering should be enough - not live-tested yet, the
    # ZenRows account was out of credits when this was added.
    'exhibitions.asianart.org': {'premium_proxy': 'true'},
    # Art Museum at the University of Toronto (WEBSITE-87): 403s scripted requests from
    # any connection (a browser is fine). A server-rendered WordPress site, so premium
    # proxy alone is tried first - not live-tested; if CI still gets a 403, add js_render.
    'artmuseum.utoronto.ca': {'premium_proxy': 'true'},
    # Armory Center for the Arts (WEBSITE-90): fine from a normal connection, 403s
    # GitHub Actions' IPs (seen 2026-11-04). Premium proxy alone worked on the first refresh, then
    # ZenRows answered 422 ("try enabling javascript rendering") in CI on 2026-11-08, so js_render
    # is added (25 credits a request, about 190 a month). Not live-tested with it yet.
    'www.armoryarts.org': {'premium_proxy': 'true', 'js_render': 'true'},
    # Galerie Simon Blais (Montreal): 403s GitHub Actions' IPs on every run since 2026-11-06 (fine from
    # a normal connection). A server-rendered page, so premium proxy alone is tried first (10 credits,
    # about 76 a month) - not live-tested (no proxy key locally); if ZenRows answers 422 or CI still
    # gets a 403, add js_render as for Marin Civic Center.
    'galeriesimonblais.com': {'premium_proxy': 'true'},
    # Mills College Art Museum (WEBSITE-99): Cloudflare answers 403 to scripted requests from any connection
    # (a browser is fine). One server-rendered WordPress page, so premium proxy alone is tried first (10
    # credits, about 76 a month) - not live-tested (no proxy key locally); if ZenRows answers 422 or CI still
    # gets a 403, add js_render as for Marin Civic Center.
    'mcam.oakland.northeastern.edu': {'premium_proxy': 'true'},
    # Creative Growth Art Center (WEBSITE-93): fine from a normal connection (the page is about 600 KB and
    # its titles, dates and image data are in the HTML), 403 from GitHub Actions' IPs in every CI run
    # since Nov 3. One page, so premium proxy alone is tried first (10 credits, about 76 a month) - not
    # live-tested (no proxy key locally); if ZenRows answers 422 or CI still gets a 403, add js_render.
    'creativegrowth.org': {'premium_proxy': 'true'},
    # SFAC Galleries (WEBSITE-109, WEBSITE-123): its sf.gov page reads fine from a normal connection, but GitHub's servers get an
    # AWS WAF challenge instead (CloudFront answers 202 with an empty body, found 2026-11-14 with the Check scrapers workflow's
    # allow_proxy option). Premium proxy alone was tried first and the daily runs of 11-13 and 11-14 came back as a 1,962-byte
    # page with no title, which is the challenge's own script page: it needs a real browser to run. js_render (25 credits a
    # refresh, about 190 a month on the 4-day schedule in main.py's PROXIED_VENUES) is what ZenRows' AWS WAF guide says to add.
    # js_render alone did not help: the daily runs of 11-14 and 11-15 still got the 1,986-byte page with no title (the log line
    # "SFAC Galleries stored no events; fetched ..." says so), and neither did adding wait=5000 (a Probe page run on 11-15 got
    # a 2,398-byte "verify you're not a robot" page). What worked in that Probe run is wait_for=h3, which holds the response
    # until the real page has drawn an <h3> (a show title), so the challenge has finished: 117 KB, the real title, and the
    # scraper read all 3 shows from it. proxy_country=us as for Dia and El Museo. Same 25 credits. A selector with a space
    # cannot go through the Probe workflow's options, so it is the bare tag.
    'www.sf.gov': {'premium_proxy': 'true', 'js_render': 'true', 'proxy_country': 'us', 'wait_for': 'h3'},
    # New York, tier 4 (WEBSITE-121). Each answers GitHub's servers (and a plain script) with a Cloudflare 403 or a
    # Vercel 429, and reads fine in a browser; the HTML a browser gets before any script runs already holds the
    # shows (the Met's and Brooklyn Museum's cards, MoMA's cards, Gagosian's cards, Hauser & Wirth's __NEXT_DATA__),
    # so premium proxy alone is tried first (10 credits a page, about 76 a month; Gagosian reads two pages) - not
    # live-tested (no proxy key locally). If ZenRows answers 422 or the log says "no ... exhibition found", add
    # js_render (25 credits) and, for a 422 RESP001, proxy_country=us.
    'www.metmuseum.org': {'premium_proxy': 'true'},
    'www.moma.org': {'premium_proxy': 'true'},
    'www.brooklynmuseum.org': {'premium_proxy': 'true'},
    # Gagosian answered 422 RESP001 ("try enabling javascript rendering") on its first run (2026-11-15), so it
    # has js_render (25 credits a page, two pages, about 380 a month) and proxy_country=us.
    'gagosian.com': {'premium_proxy': 'true', 'js_render': 'true', 'proxy_country': 'us'},
    'www.hauserwirth.com': {'premium_proxy': 'true'},
    # David Zwirner (WEBSITE-131): its exhibitions page answered a direct fetch with a 403 from CloudFront (919 bytes, no
    # title) in the daily runs of 2026-11-18 and 11-19 and from a laptop, after working on 11-17. Probe page run
    # 2026-11-19: premium_proxy alone returned 200, 205 KB, with the 12 cards the scraper reads, so it needs no js_render
    # (10 credits a refresh; it is on the 8-day list below, about 40 a month).
    'www.davidzwirner.com': {'premium_proxy': 'true'},
    # Asia Society Museum (two pages), El Museo del Barrio and the Museum of the Moving Image: Cloudflare
    # challenges, fine in a browser, server-rendered. premium_proxy alone first (10 credits a page) - not live-tested.
    # Asia Society's Upcoming page answered 422 RESP001 on 2026-12-02, so a page that gets that answer is fetched again
    # with js_render (25 credits) through PROXY_JS_RETRY_HOSTS, and only that page pays the extra (WEBSITE-144).
    'asiasociety.org': {'premium_proxy': 'true'},
    # El Museo answered 422 RESP001 ("try enabling javascript rendering") on its first run (2026-11-15), so it has
    # js_render (25 credits, about 190 a month) and proxy_country=us.
    'elmuseo.org': {'premium_proxy': 'true', 'js_render': 'true', 'proxy_country': 'us'},
    'movingimage.org': {'premium_proxy': 'true'},
    # Dia (Dia Chelsea): a Cloudflare challenge that only page rendering gets past (found 2026-11-15 with the Probe
    # page workflow: js_render + proxy_country=us returned the page, 25 credits, about 190 a month).
    # The first daily run got only 6 KB (the shell, before its show cards had loaded) where the probe got 67 KB, so
    # wait=5000 holds the page for 5 seconds (probe: 69 KB, same 25 credits).
    'diaart.org': {'premium_proxy': 'true', 'js_render': 'true', 'proxy_country': 'us', 'wait': '5000'},
    # Oakland Museum of California and the Royal Ontario Museum (403) and The Drawing Center (429) began refusing the
    # daily runs in early December 2026. Probe page runs on 2026-12-10: premium_proxy alone got 422 for the first two,
    # which need js_render (25 credits), and 200 for The Drawing Center (10 credits).
    'museumca.org': {'premium_proxy': 'true', 'js_render': 'true'},
    'www.rom.on.ca': {'premium_proxy': 'true', 'js_render': 'true'},
    'drawingcenter.org': {'premium_proxy': 'true'},
}
# Sites whose server doesn't send its intermediate certificate: browsers fetch it themselves, Python
# fails with "unable to get local issuer certificate". The intermediates (public CA certificates) are
# kept in certs/intermediates.pem and added to the standard roots for these hosts only; verification
# stays on. (A site with an expired certificate or a broken TLS setup is not fixable this way.)
EXTRA_CA_HOSTS = ('theimagecentre.ca',)
INTERMEDIATES_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'certs', 'intermediates.pem')
_ca_bundle = None


def verify_for(url):
    """The `verify` argument for requests.get(url): True, or for a host in EXTRA_CA_HOSTS a CA bundle of
    the standard roots plus certs/intermediates.pem."""
    global _ca_bundle
    host = urlparse(url).netloc.lower()
    if not any(host == h or host.endswith('.' + h) for h in EXTRA_CA_HOSTS):
        return True
    if _ca_bundle is None:
        with open(certifi.where()) as roots, open(INTERMEDIATES_FILE) as extra:
            bundle = tempfile.NamedTemporaryFile('w', suffix='.pem', delete=False)
            bundle.write(roots.read() + '\n' + extra.read())
            bundle.close()
        _ca_bundle = bundle.name
    return _ca_bundle

ZENROWS_API_URL = 'https://api.zenrows.com/v1/'
ZENROWS_API_KEY = os.environ.get('SCRAPER_PROXY_API_KEY')

# Set once ZenRows answers 402 (account out of credits). Every later proxied
# request in the run would fail the same way, so fetch_and_parse stops sending
# them and main.py skips the remaining proxied scrapers.
PROXY_EXHAUSTED = False

# Hosts whose pages ZenRows sometimes refuses with a 422 RESP001 ("try enabling javascript rendering") on a plain fetch and
# serves with js_render (WEBSITE-138). A page that gets that answer is fetched once more with js_render, 25 credits instead of
# 10, so the dearer fetch is paid only for the pages that need it. MoMA: 5964 (Ana Mendieta) was refused in four daily runs in
# a row, and probes on 2026-11-18 got 200 with js_render on both pages that a plain fetch had refused. Asia Society Museum
# (WEBSITE-144): its Upcoming page answered the same 422 in the daily run of 2026-12-02 and was dropped (existing data kept).
PROXY_JS_RETRY_HOSTS = frozenset({'www.moma.org', 'asiasociety.org'})
# How many pages were fetched a second time with js_render in this run (descriptions.py adds their credits to its report)
PROXY_JS_RETRIES = 0

# Pages already fetched through the proxy in this run, by URL (their raw HTML). main.py turns it on for a run (an empty
# dict); None, the default, means off, so tests and one-off calls always fetch. Lets two scrapers that read the same
# page (Gagosian's New York and Beverly Hills scrapers, main.PROXY_SHARED_FETCH) pay for it once.
PROXY_PAGE_CACHE = None

# Proxied venues are refreshed about every PROXY_REFRESH_DAYS days (main.py). Their
# "past exhibitions" pages change rarely but cost as much as any other page, so they
# are pulled on every second refresh only, about every 8 days. Which refreshes those
# are comes from the calendar (no stored state): a venue's refreshes fall 4 days
# apart, so they alternate between even and odd 4-day blocks.
PROXY_REFRESH_DAYS = 4

# Proxied venues whose shows run for weeks or months and that cost the most per refresh (25 credits a
# page with page rendering, or two pages) refresh about every 8 days instead, which saves around 700
# credits a month. David Zwirner is here for its shows' length, not its cost (10 credits a page). Names are
# the scraper's name in main.py's PROXIED_VENUES, which is also the venue name the data is stored under.
# None of them reads past-exhibition pages (those follow the 4-day blocks).
PROXY_SLOW_REFRESH_DAYS = 8
PROXY_SLOW_VENUES = frozenset({
    "Gagosian", "Dia Chelsea", "El Museo del Barrio", "Asia Society Museum",
    "SFAC Galleries", "Marin Civic Center", "Armory Center for the Arts", "David Zwirner",
    "Gagosian Beverly Hills", "Oakland Museum of California", "Royal Ontario Museum", "The Drawing Center",
})

def proxy_refresh_days(venue):
    """How many days between refreshes of a proxied venue."""
    return PROXY_SLOW_REFRESH_DAYS if venue in PROXY_SLOW_VENUES else PROXY_REFRESH_DAYS

# main.py sets this while it runs a venue that was named on the command line
# (--venues), which always fetches everything.
FORCE_PAST_PAGES = False

def past_pages_due(env='prod', today=None):
    """True if a proxied scraper should fetch its past-exhibition pages in this run."""
    if env != 'prod' or FORCE_PAST_PAGES or not ZENROWS_API_KEY:
        return True    # dev runs, named venues and direct (free) fetches always get everything
    today = today or dt.date.today()
    return (today.toordinal() // PROXY_REFRESH_DAYS) % 2 == 0

def _proxy_get(url, proxy_params):
    """GET through ZenRows, retrying once on a timeout or transient error."""
    for attempt in range(1, PROXY_ATTEMPTS + 1):
        try:
            response = requests.get(
                ZENROWS_API_URL,
                params={'url': url, 'apikey': ZENROWS_API_KEY, **proxy_params},
                timeout=PROXY_TIMEOUT,
            )
        except (requests.Timeout, requests.ConnectionError) as e:
            if attempt == PROXY_ATTEMPTS:
                raise
            logging.warning(f"Proxy request for {url} failed ({type(e).__name__}); retrying.")
        else:
            if response.status_code != 429 and response.status_code < 500 or attempt == PROXY_ATTEMPTS:
                return response
            logging.warning(f"Proxy request for {url} returned {response.status_code}; retrying.")
        time.sleep(PROXY_RETRY_DELAY)

# Some sites answer a runner they distrust with a "200 OK" bot-check page instead of an error, so the scraper
# finds no shows and reports only "no exhibitions found". Say what the page really was.
BLOCK_PAGE_TITLE_RE = re.compile(
    r'just a moment|attention required|access denied|are you (?:a )?(?:human|robot)|verify you are (?:a )?human|'
    r'security check|captcha|request blocked|forbidden|too many requests', re.IGNORECASE)


def _warn_if_block_page(url, soup):
    title = soup.title.get_text(' ', strip=True) if soup.title else ''
    if BLOCK_PAGE_TITLE_RE.search(title):
        logging.warning(f"{url} answered with what looks like a bot-check or block page (title {title[:80]!r}); "
                        "the site may be blocking this connection.")


def fetch_json(url, query=None, headers=None):
    """GET `url` (or, with `query`, POST it as a GraphQL query) and return the parsed JSON, or None
    if the request fails or the answer isn't JSON. For sites that load their shows from a public
    JSON endpoint instead of putting them in the page (these are not routed through the proxy)."""
    request_headers = {'User-Agent': 'Mozilla/5.0', **(headers or {})}
    try:
        if query is not None:
            response = requests.post(url, json={'query': query}, headers=request_headers,
                                     timeout=REQUEST_TIMEOUT, verify=verify_for(url))
        else:
            response = requests.get(url, headers=request_headers, timeout=REQUEST_TIMEOUT, verify=verify_for(url))
        response.raise_for_status()
        return response.json()
    except (requests.RequestException, ValueError) as e:
        logging.error(f"Error fetching {url}: {e}")
        return None


# ZenRows options for the JSON feeds of sites on the ArtCloud (artcld.com) platform, whose firewall refuses a
# GitHub Actions address on some runs. Not live-tested (no proxy key locally): if CI still gets a 403 or ZenRows
# answers 422, the log says why; try adding 'proxy_country' or 'js_render'.
ARTCLOUD_PROXY = {'premium_proxy': 'true'}


def fetch_json_via_proxy(url, query=None, proxy_params=None):
    """GET a public JSON endpoint through ZenRows and return the parsed JSON, or None if there is no proxy key,
    the account is out of credits, or the request or the answer fails. For a JSON feed that answers a GitHub
    Actions address with a 403 on some runs ("Ip Forbidden") but is fine from a residential one: the caller tries
    the feed directly first (free) and comes here only when that fails, so the credits (10 for a premium proxy
    request) are spent only on the days the feed is blocked."""
    global PROXY_EXHAUSTED
    if not ZENROWS_API_KEY or PROXY_EXHAUSTED:
        return None
    full_url = f"{url}?{urlencode(query)}" if query else url
    try:
        response = _proxy_get(full_url, proxy_params or {'premium_proxy': 'true'})
        if response.status_code == 402:
            PROXY_EXHAUSTED = True
            logging.error("ZenRows reports the account is out of credits (402); "
                          "skipping all remaining proxied fetches this run.")
            return None
        if response.status_code >= 400:
            logging.error(f"ZenRows refused {full_url} ({response.status_code}): {response.text[:300]}")
        response.raise_for_status()
        return response.json()
    except (requests.RequestException, ValueError) as e:
        logging.error(f"Error fetching {full_url} through the proxy: {e}")
        return None


def fetch_and_parse(url, headers=None):
    global PROXY_EXHAUSTED, PROXY_JS_RETRIES
    request_headers = {'User-Agent': 'Your Bot 0.1'}
    if headers:
        request_headers.update(headers)

    proxy_params = PROXY_DOMAINS.get(urlparse(url).netloc)
    started = time.monotonic()

    if proxy_params and ZENROWS_API_KEY and PROXY_PAGE_CACHE is not None and url in PROXY_PAGE_CACHE:
        content = PROXY_PAGE_CACHE[url]
        logging.info(f"Reusing {url}, fetched through the proxy earlier in this run (no credits).")
        soup = BeautifulSoup(content, 'html.parser')
        _note_fetch(url, 'reused', len(content), soup.title.get_text(' ', strip=True) if soup.title else '', '', 0.0)
        return soup

    try:
        if proxy_params and ZENROWS_API_KEY:
            if PROXY_EXHAUSTED:
                logging.info(f"Not fetching {url}: the ZenRows account is out of credits.")
                return None
            # Routed through ZenRows. It manages its own User-Agent and
            # browser fingerprinting for the anti-bot path, so our usual
            # headers (e.g. a scraper's custom browser UA) don't apply here -
            # only our own URL and the domain's minimum required params go.
            response = _proxy_get(url, proxy_params)
            if (response.status_code == 422 and 'RESP001' in (response.text or '') and not proxy_params.get('js_render')
                    and urlparse(url).netloc in PROXY_JS_RETRY_HOSTS):
                logging.warning(f"ZenRows refused {url} (422 RESP001); fetching it once more with js_render (25 credits).")
                PROXY_JS_RETRIES += 1
                response = _proxy_get(url, {**proxy_params, 'js_render': 'true'})
            if response.status_code >= 400 and response.status_code != 402:
                # ZenRows explains a refusal in the body (e.g. a 422 for a site its basic options can't
                # get past); without it the log only says "Unprocessable Entity"
                logging.error(f"ZenRows refused {url} ({response.status_code}): {response.text[:300]}")
            if response.status_code == 402:
                PROXY_EXHAUSTED = True
                logging.error("ZenRows reports the account is out of credits (402); "
                              "skipping all remaining proxied fetches this run.")
        else:
            if proxy_params:
                logging.warning(
                    f"{urlparse(url).netloc} needs the proxy to work from CI but "
                    f"SCRAPER_PROXY_API_KEY isn't set; fetching directly (likely to fail)."
                )
            response = _direct_get(url, request_headers)
        _note_fetch(url, response.status_code, len(getattr(response, 'content', b'') or b''),
                    '', (getattr(response, 'headers', None) or {}).get('Server', ''), time.monotonic() - started)
        response.raise_for_status()
        if proxy_params and ZENROWS_API_KEY and PROXY_PAGE_CACHE is not None:
            PROXY_PAGE_CACHE[url] = response.content
        soup = BeautifulSoup(response.content, 'html.parser')
        if not (proxy_params and ZENROWS_API_KEY) and _looks_empty(soup):
            logging.warning(f"{url} came back nearly empty ({len(response.content)} bytes); trying once more.")
            time.sleep(DIRECT_RETRY_DELAY)
            response = _direct_get(url, request_headers)
            response.raise_for_status()
            soup = BeautifulSoup(response.content, 'html.parser')
        title = soup.title.get_text(' ', strip=True) if soup.title else ''
        if FETCH_LOG and FETCH_LOG[-1]['url'] == url:
            FETCH_LOG[-1]['title'], FETCH_LOG[-1]['bytes'] = title, len(response.content)
        _warn_if_block_page(url, soup)
        return soup
    except requests.RequestException as e:
        logging.error(f"Error fetching {url}: {e}")
        _note_fetch(url, 'failed', 0, type(e).__name__, '', time.monotonic() - started)
        return None
