# Running and maintaining Art Basil

Day-to-day operation: what runs automatically, how to tell when something is
wrong, and what to do about it. To add a scraper, see
[ADDING_A_REGION.md](ADDING_A_REGION.md); for emailed events, see
[SUBMISSIONS.md](SUBMISSIONS.md).

## What runs automatically

`.github/workflows/scrape-exhibitions.yml` is set to start every day at about
4am Pacific (12:17 UTC in winter, PST; 11:17 UTC in summer, PDT). Cron has no
time zones, so **change the hour when the clocks change** (mid March and early
November). GitHub also starts scheduled runs late when it is busy, most of all at
the start of an hour, so the minute is off the hour; before that change the runs
were starting 4 to 9 hours after their time, and a run can still be late. A
manual run is `gh workflow run "Daily Exhibition Scraper" --ref main`.

1. runs `python main.py` (all regions; takes about 10 minutes)
2. commits the changed `docs/data/*_events.json` files and `db_size.csv` as
   "Update exhibition data [skip ci]" and pushes to `main`, which publishes the
   site (GitHub Pages)

The run goes **red** (and GitHub emails you) if any scraper crashed. The other
scrapers still run and their data is still committed. You can also start a run
by hand with `gh workflow run scrape-exhibitions.yml --ref main`, but see
[the proxy section](#proxied-venues-and-the-zenrows-budget) first.

## Knowing something is wrong

At the end of each run, the **job summary** on the Actions run page lists:

- **Crashed scrapers** — a scraper raised an exception (`scraper_health.py`)
- **Stale venues** — a venue whose newest scraped event hasn't been refreshed
  in 7 days. A blocked or redesigned site usually just logs an error and
  carries on, so this is how silent failures get caught. Manual and archive
  events are ignored.
- **Shows not seen on the venue's site** — a current or upcoming event its working
  scraper hasn't reported for 21 days. The stale-venue check can't see these: while a
  scraper refreshes a venue's other events the venue looks healthy, yet a show that
  dropped off the listing, or moved to a page the scraper doesn't read, would otherwise
  sit on the site as current or upcoming forever (LACMA's permanent installations did,
  because its "Ongoing" tab wasn't scraped). For each one, look at the venue's site:
  if the show is over, mark it past by hand or let it age out; if it is still on, the
  scraper is missing a page or a layout, so fix the scraper.
- **Manual events to review** — hand-entered events whose show is about to end,
  or whose page disappeared (`manual_check.py`)

For detail, read the job log. The most useful search is for the venue name, or
`WARNING` / `ERROR`:

```bash
gh run list --workflow=scrape-exhibitions.yml --limit 3
JOB=$(gh run view <run-id> --json jobs -q '.jobs[0].databaseId')
gh api /repos/slimtomatillo/art-basil/actions/jobs/$JOB/logs | grep -E " - (WARNING|ERROR) - "
```

## A venue stopped updating

Find the venue in the log, then work out which of these it is:

| What the log shows | Cause | Fix |
|---|---|---|
| `Error fetching <url>: 403` / `429`, or a "Just a moment" page, but the site loads fine in your browser | The site blocks GitHub's servers | Route it through the proxy (below) |
| `402 Payment Required` from `api.zenrows.com` | The ZenRows credits are used up | Wait for the monthly reset, or buy a plan (below) |
| `Read timed out` from `api.zenrows.com` | A slow proxy render | Retried once automatically; if it persists, check the site manually |
| An `AttributeError` / `NoneType` crash or warning inside the scraper, or "found 0 events" | The site's page layout changed | Fix the scraper's selectors; look at the live page first |
| Nothing wrong in the log, but no events | The venue may genuinely have none (a closed museum, a gap between seasons) | Check the venue's site |
| `<venue> stored no events; fetched <url> (200, 1962 bytes, title '', ...)` | The scraper stored nothing. The line says what each page it fetched was: a tiny page with no title is a block or error shell; a normal-sized page with a real title is a layout change or a gap between shows | Compare with the live page, as above |

A direct fetch is already tried twice (a timeout, a connection error, a 429 or 5xx, or a page that comes back empty); a 403 is not.
So a venue that finds nothing on one day and its shows the next is usually a block, not a bug; the "stored no events" line is how to
tell (WEBSITE-123). A venue that has read fine from a laptop but empty from CI on two runs in a row is worth a closer look.

Reproduce a problem locally without writing any data:

```bash
python main.py --env dev --venues "Wattis Institute" --no-summary
```

Several expected warnings appear in every run and are not problems (as of
October 2026): the Contemporary Jewish Museum is temporarily closed so it has no
current or upcoming shows, and a few old archive entries (SF Women Artists,
ICA San Jose) have no dates anywhere on their pages.

## Running scrapers by hand

`main.py` takes options (run `python main.py --help`):

```bash
python main.py                                  # everything, as CI does
python main.py --regions sf la                  # whole regions
python main.py --venues "AGO" "Wattis Institute"   # named venues (quote names)
python main.py --skip-venues "SFMOMA"           # everything except these
python main.py --env dev                        # log only; writes nothing
python main.py --no-summary                     # skip the phase update, health checks, db_size.csv
```

Unknown region or venue names are rejected with the list of valid ones.
Without `--env dev` this writes to `docs/data/*_events.json`; CI commits to
`main` every day, so `git pull --rebase` before you push.

### Checking a few scrapers without a full run

`python check_venues.py <region> "<Venue>" ...` runs just those venues' scrapers (the same code as a daily run) against a
temporary events file, so **nothing is written to `docs/data`**, and prints what each found: every show with its phase,
dates and whether it has a description and a picture. It exits non-zero if a scraper crashed or a venue found nothing.
(`--env dev` logs only the start and end of each scraper; this shows the shows.) A venue that goes through the paid proxy
is refused unless you add `--allow-proxy`.

```bash
python check_venues.py nyc "Cooper Hewitt" "The Jewish Museum"
python check_venues.py nyc "Cooper Hewitt,The Jewish Museum"      # commas work too
```

To try the same venues **on GitHub's servers** (a site that loads from a laptop can still 403 there) run the
"Check scrapers" workflow: Actions, Check scrapers, Run workflow, or
`gh workflow run check-scrapers.yml -f region=nyc -f venues="Cooper Hewitt,The Jewish Museum"`. It saves and commits nothing,
has no proxy key (so it cannot spend credits), and shows the result on the run's summary page. It takes about a minute, against
about 15 for the daily run.

To look at the site locally, serve the `docs/` folder and open a region page:

```bash
python3 -m http.server -d docs      # then http://localhost:8000/sf/
```

## Proxied venues and the ZenRows budget

A few sites (BAMPFA, Cantor, de Young / Legion of Honor, Norton Simon,
Huntington, AGO, Southern Exposure, Asian Art Museum, Art Museum at the University of Toronto,
Armory Center for the Arts, Marin Civic Center, Galerie Simon Blais, Mills College Art Museum, Creative Growth Art Center, and in New York the Met, MoMA, Brooklyn Museum, Gagosian, Hauser & Wirth and David Zwirner) block GitHub's servers, so they are fetched
through the [ZenRows](https://www.zenrows.com) proxy. The list of hostnames and
the ZenRows options each needs is `PROXY_DOMAINS` in `utils.py`; the API key is
the repository secret `SCRAPER_PROXY_API_KEY`. Without the key those scrapers
fall back to a direct fetch, fail, and keep their old data.

**Credits are the constraint.** The free plan gives 5,000 credits a month. A
request costs 10 credits with `premium_proxy` and 25 with `premium_proxy` +
`js_render`. One refresh of every proxied venue is about 375 credits: about 255
for the current and upcoming pages, and about 120 for the past-exhibition pages
(BAMPFA, Cantor, de Young / Legion of Honor, Norton Simon, Asian Art Museum).
Refreshing everything daily would need about 11,400 a month. Instead:

- `main.py` refreshes a proxied venue only when its newest stored event is 84+
  hours old, which is **every 4 days** (about 7.6 refreshes a month). The other
  daily runs skip it. The registry is `PROXIED_VENUES` in `main.py`; a new
  proxied scraper must be added there or it will run daily.
- **Eleven venues with slowly changing shows refresh every 8 days instead** (Gagosian, Dia Chelsea, El Museo del
  Barrio, Asia Society Museum, SFAC Galleries, the Oakland Museum of California, the Royal Ontario Museum, The Drawing Center, Marin Civic Center, Armory Center for the Arts, and David Zwirner, which
  is only 10 credits a page but whose shows run for weeks): `utils.PROXY_SLOW_VENUES`,
  worth about 700 credits a month (found 2026-11-15 from the ZenRows Activity log, which is the place to see real
  per-site use). The stale-data check allows them 11 days, not 7 (`scraper_health.stale_after_days`). Add a venue to
  the set only if it reads no past-exhibition pages, which follow the 4-day blocks.
- **Past-exhibition pages are pulled only on every second refresh** (about every
  8 days), because they change rarely. The choice comes from the calendar
  (`utils.past_pages_due`: `date.toordinal() // 4` is even), so there is no stored
  state. A scraper with a past page wraps that fetch in `past_pages_due(env)`.
- That comes to about **2,400 credits a month** (255 x 7.6 + 120 x 3.8), around
  half the allowance, which leaves about 2,600 for new proxied venues. A venue
  with one 10-credit page costs about 76 a month, and one 25-credit page about 190.
- **Event descriptions also spend from this pool** (WEBSITE-118, `descriptions.py`): at most 4 proxied event pages a
  run, about 100 credits a day at most. The 67 events waiting cost about 1,600 credits once (AGO 750, de Young and
  Legion of Honor 575, Cantor 150, Norton Simon 100, University of Toronto 40), so in the month it runs the total
  could reach about 4,000 of the 5,000. After that, only newly listed shows (a handful a month). It runs after the
  regular scrape, so the regular refreshes get their credits first, and it stops at the first `402`. To switch it
  off, set `PROXY_PAGES_PER_RUN = 0` in `descriptions.py`.
- **Oakland Museum of California, Royal Ontario Museum and The Drawing Center** went on the proxy on 2026-12-10, after
  403s (the first two) and 429s in the daily runs. The Oakland Museum and the ROM need `js_render` (`premium_proxy` alone
  got 422 in Probe page runs); The Drawing Center needs only `premium_proxy`. Per 8-day refresh: ROM 25 credits (one
  page), The Drawing Center about 90 (the listing and 8 show pages), the Oakland Museum 25 for the listing plus 25 for
  each show page it reads. It reads a show page only for a show that is new, has no dates, or ends within 14 days
  (`stored_details` in `scrapers/sf/omca.py`); the first refresh reads most of them, about 300 credits.
- **Marin Civic Center and Armory Center for the Arts need `js_render`** (25 credits a request,
  about 190 a month each): with `premium_proxy` alone ZenRows answered 422 in CI (Armory worked
  once, then began answering 422 on 2026-11-08). Confirmed in CI on 2026-11-09: Armory fetches with
  `js_render`, and **Galerie Simon Blais** and **Mills College Art Museum** fetch with `premium_proxy` alone
  (10 credits, about 76 a month each). **Creative Growth Art Center** is set up the same way but has not made
  its first proxy fetch yet. **Marin Civic Center answered 422 (RESP001, "Could not get content") on
  2026-11-09 even with `js_render`** (WEBSITE-106). Adding `proxy_country=us` fixed it (confirmed in CI the same
  day, no extra credits): ZenRows's docs suggest a geolocation for that error, and a county site can refuse a
  non-US exit IP. If another US site answers 422 RESP001, try that first; the docs' other suggestions are
  `wait=5000` and a `Referer` header. A refused proxy request now logs ZenRows's
  explanation (the response body), so a 422 or similar says why in the run log.
- **Bartolini Gallery** (San Rafael, WEBSITE-152) is read from **MarinArts.org**, not from its county page, so it costs no
  credits. The county page (`marincounty.gov`, same site as Marin Civic Center) needs the proxy with `js_render` +
  `proxy_country=us` (25 credits a fetch; Probe page run 2026-12-03) and prints its dates without a year. MarinArts.org's venue page
  (`marinarts.org/venue/bartolini-gallery/`) lists the gallery's upcoming and past events with full dates and loads
  directly; the event page has a description and picture as structured data. Openings and one-day events are listed
  beside the exhibitions and are skipped. **If MarinArts.org gives nothing** (it can't be fetched, its page has changed, or it lists no
  current or upcoming show), the county page is read as a second look, through the proxy (25 credits), on one day in eight
  (`COUNTY_CHECK_EVERY_DAYS`, chosen by the date so no record is kept), so a gallery between shows costs about 95 credits a
  month, not 750. The log says which source was used. MarinArts.org gives the address as 10 Avenue of the Flags; the county's
  20 Avenue of the Flags is used. If the venue page changes, the log says "no events found on the MarinArts.org venue page".
- **Two JSON feeds are proxied only when they fail: Galerie Wishbone's pictures and SLATE contemporary's
  shows list** (`ARTCLOUD_PROXY` in `utils.py`, `utils.fetch_json_via_proxy`; used by
  `scrapers/mtl/belgo_galleries.py` and `scrapers/sf/slate_contemporary.py`). Both sites are on the ArtCloud
  platform, whose firewall answers GitHub Actions' address with `403 Ip Forbidden` on some runs and not on
  others (Wishbone's on 2026-11-10 and 2026-11-12, not on 11-09 or 11-11; SLATE's on 11-12). A feed is read
  directly first, which is free, and through ZenRows only when that fails, so each spends 10 credits on a blocked
  day (at most about 300 a month each if it were blocked every day, and usually well under that). Not
  live-tested: if CI still logs a 403, or ZenRows answers 422, the log says why; add `proxy_country` or
  `js_render` to `ARTCLOUD_PROXY`. Another ArtCloud site that starts failing the same way can use the same
  two lines.
- **New York tier 4 (WEBSITE-121): the Met, MoMA, Brooklyn Museum, Gagosian and Hauser & Wirth** are on the 4-day
  schedule. The Met, MoMA, Brooklyn Museum and Hauser & Wirth fetch with `premium_proxy` alone (confirmed on the first
  run, 2026-11-15; 10 credits a page, about 76 a month each). **Gagosian answered 422 RESP001** and has `js_render`
  and `proxy_country=us` (25 credits a page, two pages, about 380 a month). A Brooklyn Museum show page also
  answered 422 on the descriptions pass (one page, left without a description). Hauser & Wirth is read from the
  `__NEXT_DATA__` script (the page lists 12 of its 16 shows; the rest load as you scroll, so a New York show could
  be missing until it moves up the list).
- **MoMA pages ZenRows refuses are fetched again with `js_render`** (WEBSITE-138). A plain `premium_proxy` fetch of a MoMA
  page sometimes answers 422 RESP001 ("try enabling javascript rendering"), moving from page to page; one event page
  (Ana Mendieta) was refused in four daily runs in a row, and probes with `js_render` got through every time. So a
  host in `utils.PROXY_JS_RETRY_HOSTS` (MoMA and Asia Society) that gets that answer is fetched once more with `js_render`, only
  for that page: 25 credits on top of the 10, on the pages that need it, so the normal fetch stays at 10. The count
  is `utils.PROXY_JS_RETRIES`; the descriptions pass adds 25 credits for each to the credits it logs ("N of them fetched
  again with js_render"), and it still opens at most 4 proxied pages a run. A second refusal is not retried again, and
  neither is any other answer (a 403, or a 402 out of credits). To use it for another host, add it to the set (it must
  be on `PROXY_DOMAINS` without `js_render` already). **Asia Society Museum** (`asiasociety.org`, WEBSITE-144) is on the
  list too: its Upcoming page answered 422 RESP001 in the daily run of 2026-12-02 and was dropped (existing data kept). Its
  two pages are fetched by the scraper, not the descriptions pass, so a retry there is not added to the credits the
  descriptions line reports: look for the warning `ZenRows refused <url> (422 RESP001); fetching it once more with
  js_render (25 credits)` in the job log. It is on the 8-day refresh, so a retry costs about 25 credits a page, a few
  dozen a month at most. If a retried page is refused again (the log then says `ZenRows refused ... (422)` with no
  warning after it), the next thing to try is `proxy_country=us`, which fixed the same 422 for Marin Civic Center, Gagosian,
  El Museo and Dia.
- **David Zwirner** (`www.davidzwirner.com`, WEBSITE-131): the exhibitions page worked on a direct fetch until
  2026-11-17, then answered a 403 from CloudFront (919 bytes, no title) in the daily runs of 11-18 and 11-19 and from a
  laptop too. A Probe page run (2026-11-19) with `premium_proxy` alone returned 200, 205 KB, with the 12 cards the
  scraper reads, so there is no `js_render` (10 credits a refresh, about 40 a month on the 8-day list). The card for
  one show (Yoshitomo Nara) came back without a picture in the proxied HTML; a picture already stored is kept.
  Its show pages are on the proxy now too, so the descriptions pass can spend 10 credits on each (at most 4 pages a
  run, WEBSITE-118).
- **Asia Society Museum (two pages), El Museo del Barrio and the Museum of the Moving Image** (WEBSITE-121, tier 4)
  are proxied with `premium_proxy` alone (10 credits a page, about 76 a month a page, so about 300 in all) and are on
  the 4-day schedule. First run (2026-11-15): the Museum of the Moving Image worked; **El Museo answered 422 RESP001**
  and now has `js_render` and `proxy_country=us` (25 credits, about 190 a month); Asia Society fetched fine but its
  reader missed the dates (split over two lines), fixed. **The Morgan and Dia are not built:** Dia's Cloudflare
  check never cleared even in a real Chrome, and the Morgan's listing is only pictures (titles and dates are on each
  show's page, about 16 pages, about 1,200 credits a month).
- **New York tier 5 (WEBSITE-121) is read directly, with no proxy** (each page read fine from a normal connection;
  confirm in CI with the Check scrapers workflow, and move a venue to `PROXY_DOMAINS` and `PROXIED_VENUES` if it
  answers 403): the New Museum (the shows are in the page's `__NEXT_DATA__`), Gladstone Gallery (its Gatsby data file
  `/page-data/exhibitions/page-data.json`), MoMA PS1, 303 Gallery, Artists Space and Matthew Marks Gallery, and
  then Jack Shainman Gallery (the dates and location are on each show's page; The School, in Kinderhook, is left out),
  the Museum of Chinese in America (its home page links the shows as `/event/<slug>`, picked by "Category
  Exhibition") and Sikkema Malloy Jenkins (the `h2` links on `/current-exhibitions`). **Not built:** Dia (its
  Cloudflare check never clears, even in a browser) and the Morgan (the listing is only pictures, about 1,200
  credits a month for the show pages); Marlborough New York (marlboroughnewyork.com lists only shows up to April
  2024) and Perrotin (built in the browser, no readable list) have nothing to read; Casey Kaplan ("coming soon"),
  Greene Naftali (a bad certificate), Team Gallery and Storefront (did not load) could not be reached.
- **Dia Chelsea** (`diaart.org`, WEBSITE-121) needs `js_render` + `proxy_country=us` (25 credits, about 190 a month;
  found 2026-11-15 with the **Probe page** workflow, which fetches one URL through the proxy and keeps the HTML as a
  run artifact: `gh workflow run probe-page.yml -f url=... -f options="js_render=true proxy_country=us"`, 10 or 25
  credits a fetch). The listing is `/exhibition/exhibitions-projects` (`/exhibitions` is a 404, which the Cloudflare
  challenge had hidden); only shows "at Dia Chelsea" are read, not Beacon, Bridgehampton or touring ones.
- **SFAC Galleries (`www.sf.gov`) is proxied with `premium_proxy`, `js_render`, `proxy_country=us` and `wait_for=h3`** (25 credits a
  refresh, about 190 a month on the 4-day schedule). GitHub's servers get an **AWS WAF challenge** from sf.gov (CloudFront answers
  `202` with an empty body; found 2026-11-14 by running the Check scrapers workflow with its `allow_proxy` option, which fetches a
  proxied venue directly and costs nothing). `premium_proxy` alone returned the challenge's own 1,962-byte script page (no title,
  no sections); adding `js_render` still returned a 1,986-byte one in the daily runs of 11-14 and 11-15 (the "stored no events;
  fetched ..." line says so), and `wait=5000` a 2,398-byte "verify you're not a robot" page in a Probe page run. A fixed wait
  does not help; **`wait_for=h3`** (hold the response until a show title has been drawn) returned the real 117 KB page, and the
  scraper read all 3 shows from it (Probe page run, 2026-11-15, 25 credits). If it stops working, the log's "no current or
  upcoming exhibition found" line has the page title and size. The Probe page workflow splits its options on spaces, so a
  `wait_for` selector there has to be a bare tag or class with no spaces.
- A failed fetch leaves a venue's data old, so it is retried on the next daily
  run rather than waiting another 4 days. (The stale-data check flags a venue
  after 7 days.)
- On the first `402` in a run, all proxying stops for that run and the remaining
  proxied venues are skipped with one warning.
- `--venues` always runs the venue, ignoring the 4-day gate, and fetches its past
  pages too.

So avoid manual workflow runs on a day when the proxied venues are due, and
avoid live-testing ZenRows options casually: each spends real credits. Check
remaining credits in the ZenRows dashboard; the figures above are estimates from
counting each scraper's fetches, not measured usage. The schedule is covered by
`tests/test_proxy_schedule.py`. If 4-day freshness isn't enough, the alternative
is a paid ZenRows plan.

To add a blocked site, see section 2f of [ADDING_A_REGION.md](ADDING_A_REGION.md).

## The map (Map view)

Map view (`docs/mapView.js`, epic WEBSITE-76) draws a map with **MapLibre GL JS** and **OpenFreeMap**'s
free vector tiles. Neither needs a key, an account or a bill, and nothing here needs renewing. What it does
rely on:

- **OpenFreeMap** (https://openfreemap.org) serves the map's style and tiles from `tiles.openfreemap.org`.
  It is run by one developer, has no SLA, and its terms let it be discontinued without notice. It is free,
  allows commercial use and publishes weekly full-planet downloads, so it can be replaced. The only
  provider-specific line in the code is `MAP_STYLE_URL` at the top of `docs/mapView.js`.
- **MapLibre GL JS** is vendored, not loaded from a CDN: `docs/vendor/maplibre-gl/` (version, hashes and how to
  update are in its `README.md`). It only changes when someone changes it.

**Knowing it broke.** Visitors see "The map couldn't load ... so here is the list instead" and the list
works as before, so a dead tile server costs the map, not the site. The daily scrape does not check it. If
the map never loads for you, open `/sf/?view=map` and look at the console and network tab; a failing
`tiles.openfreemap.org` request means the provider.

**If OpenFreeMap goes away**, in order of effort:
1. Change `MAP_STYLE_URL` to another free vector style that works with MapLibre (CARTO's basemaps need a free
   key requested by email, see their terms; Protomaps' hosted API needs a key and is non-commercial only).
   Update the attribution/privacy note in `mapView.js` (`MAP_MESSAGES.privacy`) to name the new provider.
2. Or host the tiles ourselves: a single PMTiles file on any static host plus a style that points to it
   (OpenFreeMap and Protomaps publish planet files; a regional extract is much smaller). That needs the
   `pmtiles` protocol added to the map and is the way to remove the dependency for good.

**Privacy.** Loading the map reveals the visitor's IP address to OpenFreeMap (which may use Cloudflare). The
page says so in one line under the map, and says the location from "Use my location" is never sent there.
The site already uses Google Analytics. There is no privacy page; if one is added, mention the map in it.

Google Analytics is loaded by `docs/analytics.js`, which every page includes. It only loads on artbasil.info, so visits to `localhost` or a preview do not count. A new page needs `<script src="analytics.js"></script>` (or `../analytics.js` one folder down); a test fails if a page is missing it or loads Google's tag directly.

**The comparison behind the choice** (Google Maps, Apple MapKit JS, OpenStreetMap's own tiles, CARTO) is in
the comment on WEBSITE-76 of 2026-11-09.

## What's new (the visitor page)

`docs/whats-new.html` is a short, hand-written list of what changed on the site, newest first, for visitors. It is **not** a developer changelog (git history and Jira are that). The entries are in `docs/data/whats_new.json`, one per visitor-visible change:

```json
{ "date": "2026-11-13", "title": "See one venue's shows", "text": "Click a venue's name in the list to see only its shows." }
```

* **When to add one:** when a story merges that a visitor would notice: a new venue or city, or a new feature or filter. Not for fixes (the page shows what is new, not what was wrong; a fixed broken link or a wrong pin is not announced), scraper or proxy changes, tests, dependency bumps or single-show data fixes. Make it part of closing the story (Jira comment, entry, close).
* **How to write it:** plain and warm, sentence case, one or two short sentences saying what it does for the visitor ([`BRAND.md`](BRAND.md), "How we sound"). One entry per change, not per pull request. No ticket or pull-request numbers: a test fails if one slips in.
* **Where:** add it at the top of the file (the page sorts by date anyway, and entries on the same day keep file order). `date` is `YYYY-MM-DD`; a test fails for a bad date, a missing title or text, or entries out of order.
* New venues: name them when there are a few, or give the count and the city.

## Forms and feedback (Web3Forms)

The Add Event page (an event form and a "suggest a venue" form) and the "?" feedback
dialog send their messages to info.artbasil@gmail.com through
[Web3Forms](https://web3forms.com), so the site stays static with no backend. The
shared sender is `docs/web3forms.js`; `docs/siteForms.js` drives the Add Event forms
and `docs/feedback.js` the dialog.

- **The access key** is the `WEB3FORMS_ACCESS_KEY` constant at the top of
  `docs/web3forms.js`. It is meant to be public (it can only send mail to the inbox
  it was created for), so it is committed. While it is empty every form fails with
  an honest "did not send, email us instead" message and a prefilled `mailto:` link;
  nothing is ever reported as sent unless Web3Forms accepted it.
- **Limits:** the free plan allows 250 submissions a month and has no domain
  allowlist, so anyone who copies the key can send to the inbox until the cap. Spam
  protection is a hidden checkbox (`botcheck`) plus rejecting a submit sooner than
  2.5 seconds after the form appeared; both pretend to succeed and send nothing. If
  junk gets through, add Web3Forms' hCaptcha (free) or move to a paid plan with
  trusted domains. Check the cap and history in the Web3Forms dashboard.
- **Emails** list every filled-in field under its label (Region, Event title, Venue,
  ...); the submitter's address, if given, is the reply-to.
- **Testing:** the forms' logic is covered by `node --test tests/` with a faked
  network. To test for real, submit each form once and check the inbox.

## Subject tags

Subject tags (medium and theme) are added automatically by the keyword rules in
`tagging.py`, to every event, whenever it is saved. Adding a tag is a deliberate
step: draft its rule in `PROPOSED`, get the tag approved, then add it to
`APPROVED_TAGS` and to `docs/tags.html`. After editing any rule, apply it to the
events already stored with:

```bash
python tagging.py        # safe to repeat; only ever adds tags, never removes or changes anything else
```

Rules match the title and description with the venue's own name blanked out, and
the identity-based tags (`asian-american`, `latinx`, `black-art`, `indigenous`,
`queer`) fire only on explicit language in the venue's text,
never on place names or an artist's origin. A missing tag is invisible and a
wrong one is a visible error, so prefer a rule that is slightly too narrow. A
tag a person added by hand is never removed.

### The `free` tag (admission)

`free` follows from the venue, not the text. Two rules in `tagging.py` (`venue_tags`):
every gallery that isn't a museum is free, and every venue recorded as `free` in
`docs/data/venue_admission.json` is free. That file has one entry per museum and
art center, by region and venue name: `admission` (`free`, `paid` or `unverified`),
the `source` page, the date `checked`, and a `note` (free days, parking, and so on).
Only `free` is tagged. `free` means free to see the exhibitions: a suggested
donation counts, but pay-what-you-wish, free-for-residents-only or free-some-days
venues are `paid` (the free days go in the note). A show without `free` means "not
known to be free", not "paid".

- **A new museum or art center:** add its entry (a test fails until you do), read the
  price off the venue's own site, then run `python tagging.py` to tag its events.
- **Re-checking:** policies change (MOCA, Hammer and MOCA Toronto have all changed
  theirs in recent years). About once a year, or when a venue announces a change, open
  each venue's `source`, update the entry and its `checked` date, and re-run
  `python tagging.py`. Note it only ever adds tags: if a venue stops being free, remove
  `free` from its events by hand (or with a one-off script), since `tagging.py` never
  removes tags.
- **First pass, 2026-11-06:** prices were looked up by web search. On 2026-11-09 the
  Asian Art Museum and Walt Disney Family Museum were checked on their own pages, and
  Marin MOCA and Elgiz were confirmed free (a suggested donation counts as free). The
  one `unverified` entry is Madrone Art Bar: bars are not tagged `free`, and are
  handled case by case.

## Event images

Pictures come from two places, and a wrong picture is worse than none:

1. **The scraper**, which is the main source. A scraper takes each show's picture from
   the card that holds its title on the listing page (`Listing` in
   `scrapers/tor/_common.py`, or `images.image_in_card`; see ADDING_A_REGION.md 2b-i).
   This covers most Toronto venues and Manna, Shooting Gallery and the Art Museum at
   U of T.
2. **A fallback, `images.py`**, which runs after the scrapers. It opens the page of each
   current or upcoming event that still has no image and picks a picture from it (the
   page's share image first, then its own pictures). Events that share one listing page
   are looked up together by title, the same way as in a scraper.

Either way a picture is skipped if it is an SVG, is named like a logo, icon, badge or
placeholder (or sits in an `icons/` or `logos/` folder), or is used for more than one
of a venue's shows (then it is a banner). The fallback also needs a picture of at least
25 KB; scrapers don't, since small thumbnails are fine.

- The result is stored as a normal `Image` link, so the table shows it like any other.
  `processing.py` keeps it when the scraper rewrites the event later; a scraper that
  supplies its own image always wins.
- `image_checked` on an event is the day it was last looked at; events with nothing
  found are retried every 14 days, not daily. At most 80 pages are opened per run, so a
  backlog clears over a few days.
- Pages on proxied sites are skipped (an extra fetch would spend ZenRows credits), and
  hand-entered and archived events are left alone.
- **Tracking what's still missing:** every daily run rewrites [IMAGE_AUDIT.md](IMAGE_AUDIT.md)
  (`image_audit.py`) and adds its summary to the Actions job summary. For current and
  upcoming events it gives the share with their own picture, the venues whose events show
  only the venue logo or nothing, and each such event with its page and the day its page
  was last checked. The file is committed with the data, so its history shows coverage
  over time. Print it on demand with `python image_audit.py`. Nothing is fetched for the
  audit; looking again for a better picture happens by itself (scrapers on every run,
  `images.py` every 14 days for an event with no picture), so the audit is the list for a
  person: a venue sitting in it run after run needs a better scraper, or a logo in
  `venue_images.json`. On the 1st of each month the "Monthly Picture Audit Reminder"
  workflow (`.github/workflows/image-audit-reminder.yml`) opens a GitHub issue, labelled
  `image-audit`, holding the latest audit, and closes last month's. It can also be run by
  hand from the Actions tab.
- Try it without changing any data: `python images.py [region ...]` prints what it would
  add and which pictures it rejected as shared.
- **A venue's logo stands in when an event has no picture.** `docs/data/venue_images.json`
  maps a venue name to a logo or banner URL; the table shows it (kept whole, on a white
  tile) for any of that venue's events with no `Image` link, and a real picture replaces
  it as soon as one is found. To add one, find the logo on the venue's site (its
  `og:image`, a header image or `apple-touch-icon`), check it loads from another site,
  and add a line. The name must match the venue's `venue` string exactly. A venue with no
  logo online (or a site that isn't up yet) can have one kept in the repo: put the file in
  `docs/images/venues/` and give its site path, e.g. `"/images/venues/kubart-gallery.jpg"`. Today it covers
  Marin Society of Artists (its pages carry only the society's logo), Sanchez Art Center,
  Creative Growth, Jessica Silverman and Paul Petro. After a daily run, a venue that
  still shows blank thumbnails is a candidate: look for it with
  `python images.py` (events listed as not found) or on the site.
- **http-only sites** (Sanchez Art Center) can't show their pictures on our https pages,
  so those pictures go through `images.weserv.nl`, a free image proxy
  (`images.secure_image_url`). If that service ever goes away, those thumbnails vanish
  quietly (the page hides a broken picture) and the logo fallback does not apply to them;
  copying the files into `docs/` would be the replacement.
- **Heavy pictures are shrunk automatically.** Some venues serve full-size originals (CAAM's
  are 5-8 MB PNGs). After each scrape `images.shrink_heavy_images` measures every current and
  upcoming event's picture from its response headers (nothing is downloaded) and swaps any over
  700 KB for a small JPEG copy from the same proxy (`images.resized_image_url`), but only after
  checking that the proxy really serves it, so a site that blocks the proxy keeps its original.
  Scrapers write the original link again on their next run and the step repeats, so it is
  redone daily. The table also lazy-loads thumbnails, so rows below the fold load their pictures
  as they are scrolled to. The copy is a JPEG, so a transparent logo would lose its transparency:
  that is why only event pictures are shrunk, never `venue_images.json`.
- `image_checked` only counts while an event still points at the same Event Page. When a
  scraper starts linking a show's own page instead of a listing, the page is looked at
  again on the next run rather than after 14 days.
- Creative Growth's picture is not in its page's HTML: the page is built by JavaScript
  from a JSON blob, which its scraper reads (the image block that links to the show's
  page), and the Event Page link now goes to the show's own page.
- Paul Petro's listing has no pictures, so its scraper links each show to the show's own
  page and the fallback takes the picture from there.

## Event descriptions

The site's search reads each event's `description` (WEBSITE-39), and tagging reads it for subject tags, so an event
with none can only be found by its title, venue and tags. New scrapers fill it themselves (`ADDING_A_REGION.md`,
2b-ii). For events whose scraper supplies none, there is a fallback, **`descriptions.py`** (WEBSITE-115), which
runs after the scrapers, the way `images.py` does for pictures:

1. For each current or upcoming event with no description and an Event Page link, it opens that page (at most
   100 pages a run, so a backlog clears over a few days) and takes the best text, in this order: the page's
   structured data (JSON-LD), `og:description`, `twitter:description`, the meta description, then the first real
   paragraphs of the page's main content. If the main content has none (a page whose `<article>` is not where the
   text is, or whose text sits in a `<header>` block, as at the Image Centre), the whole page is tried, still leaving
   out navigation, footers and site headers (a header that holds a menu).
2. **A wrong blurb is worse than none**, so a candidate must be long enough, not boilerplate (cookie notices, a menu
   bar, "Visit our website to learn more"), not start with dates, a reception, an invitation ("Join us...") or a credit
   line, not be a program announcement ("IN PERSON RSVP...", "In conversation...") or a gallery describing itself, not be
   a run of names or a caption, and use a significant word of the show's title (a site-wide tagline doesn't). **If no
   candidate on the page names the show** (a blurb often shares no word with a title like "Spotlight"), a second pass
   accepts a text of at least 150 characters that does **not open by naming the venue** (a tagline almost always does),
   but only on a page that is itself about the show (a word of its title is in the page's address, `<title>` or first
   heading), so that a listing of several shows can't lend its first paragraph to the wrong one. The strict pass always
   runs first over every candidate, so this only fills what would otherwise be blank. Ticketing
   sentences ("Purchasing Museum admission grants...") are cut, a first sentence that opens several of a venue's
   descriptions is cut, and the same text for several shows is dropped. The text is plain and at most 500
   characters, cut at a sentence end.
3. What it finds is stored with `"description_source": "page"`; `processing.keep_found_description` keeps it when a
   scraper later rewrites the event without one (a description the scraper supplies always wins). The subject tags
   are added from it. `description_checked` is the day an event was last looked at, so one with nothing to find is
   retried only every 14 days, and it only counts while the event points at the same page.

**Shows that share one listing page** (their "Event Page" is the venue's exhibitions page, as at most galleries;
WEBSITE-117) are looked up through their cards: `images.card_links` finds each show's own page from the card that
holds its title on the listing (a link around the title; else a link in the card whose text or address uses a word of
the title; else the card's only link; always on the venue's own site, never the listing itself, and a link that turns
up for two shows is dropped), and that page is read like any event page. The stored "Event Page" link is **left as the
scraper wrote it**: only the description is taken from the show's own page, so a wrong guess can cost a description
but never puts a wrong link on the site. The page limit is checked before each page or listing, so a listing's own
show pages can go a little over it.

**Paid-proxy sites** (AGO, de Young and Legion of Honor, Cantor, Norton Simon, the Art Museum at the University of
Toronto) cost ZenRows credits per page, so they are handled last and sparingly (WEBSITE-118): at most
`PROXY_PAGES_PER_RUN` (4) of their event pages are fetched in a run, the cheapest first, after the regular scrape
has had its credits, and the pass stops at the first "out of credits" answer (`utils.PROXY_EXHAUSTED`; that is not
remembered as "nothing there", so it asks again next run). **A failed fetch** (as opposed to a page with nothing on it) is
not stamped as looked at either, so it is asked for again next run, and **two failures in a row stop the proxied pass for
the day** (`PROXY_FAILURES_BEFORE_STOP`) and log a warning: the proxy cannot be tried outside CI, so a fault (a refused
setting, a block) should cost a couple of pages a day, not the whole queue. A paid-proxy page records the day it was
looked at in `description_proxy_checked` (the ordinary pages use `description_checked`). Each page costs what its domain's settings say (10 credits,
or 25 with `js_render`: `descriptions.proxy_credits`); the log line "Finished looking for event descriptions" says
how many proxied pages were fetched and about how many credits that was. About 67 events are waiting, about 1,600
credits in all, so the backlog clears in about two and a half weeks at about 100 credits a day at most; after that
only newly listed shows cost anything. AGO's text is in none of the usual places, so `SITE_EXTRACTORS` in
`descriptions.py` has a small rule for it (its first long `field--name-body` block inside `.node__content`). The first
run fetches only the University of Toronto's four pages (10 credits each), so the proxied path is tried for about 40
credits before the 25-credit pages begin. **To switch
it off, set `PROXY_PAGES_PER_RUN = 0`.** `python descriptions.py` (the dry run) never touches the proxy unless you add
`--proxy`.

**Some venues' own feeds carry the text, and then the scraper stores it and nothing is fetched**: the California African
American Museum's JSON feed has each show's whole text in `content.text` (markdown-ish, with stray tags), and Daniel Faria's
GraphQL API has it in `content` (HTML). Both scrapers pass it through `descriptions.feed_description` (first one or two prose
paragraphs, plain, 500 characters). They also now link to the show's public page: CAAM's `contentUrl` (the museum's internal
content path) and Daniel Faria's API `uri` (the WordPress path) both answer an error page (403 and 404) to a visitor's browser.
CAAM needs no proxy: its pages refuse the bot, but its feed is open.

**A show whose Event Page is a listing, a home page or a social page** (nothing usable on it, and it is not about the show: a word
of the show's title is in neither its address, its `<title>` nor its first heading) gets one more try: the show's card is looked
for on that page (`images.link_in_card`, the same strict rule as above) and the page the card links to is read (one more fetch, once,
and never through the paid proxy). That is how a home page that features one show (MICA) or an exhibitions index (Sprüth Magers,
Mercer Union, InterAccess) gives its show's text. **Some rules read what is glued to a text:** a menu bar ("ABOUT | ARTISTS | TOUR")
is not joined to the paragraph after it; dates and reception lines set in front of the text with nothing between them ("November 11
– 29, 2026Opening Reception: Sat. Nov. 14, 12 – 4 pm", or "Vernissage: le 6 novembre, 17h-21hExposition: ...") are dropped
(`strip_event_info`); a title set on its own line above the text is dropped; a funding credit ("is generously supported by...", "made
possible in part by...") or a series credit ("is part of ..., presented by...") is not a description. The Wattis Institute's text is in a
`main-listContainer` block with no paragraphs, so `SITE_EXTRACTORS` has a rule for it, like AGO.

What it **does not** do: Galerie Simon Blais (its pages have nothing readable in the server's HTML; `PROXIED_WITHOUT_TEXT`) and Armory Center for
the Arts (its events share one listing page) are not looked up. A listing whose cards have no recognisable link to the
show's own page gets nothing (the venue's scraper would have to read the blurb off the listing; WEBSITE-119 tracks
them: Commonwealth and Council, David Kordansky, Art Mur, Palo Alto Art Center...). On 2026-11-13 a dry run took live
coverage from 41% to 73% (LA 81%, Istanbul 83%, SF 80%, Montreal 69%, Toronto 43%, where AGO's 30 proxied events are
a third of the gap).

- **Coverage** is in the scraper health report (the job summary and the log): the share of live events with a
  description by region, and the venues with at least 3 live events and none described. A venue appearing there is a
  scraper whose blurb selector broke, or that never had one.
- **Try it without changing any data:** `python descriptions.py [region ...]` prints each description it would add
  (and the source it came from), so check a sample by eye after changing the rules.
- **A bad description** gets fixed in the rules: add the pattern to `descriptions.py` with a test in
  `tests/test_descriptions.py` using the real text. To replace one by hand, write your own `description` (and delete
  `description_source`); a description already present is never replaced.

## Fixing data by hand

- **A missing event:** add it with `submissions.py` (see
  [SUBMISSIONS.md](SUBMISSIONS.md)); hand-entered events are tagged
  `"source": "manual"`.
- **A wrong or unwanted event:** edit or delete its entry in
  `docs/data/<region>_events.json` (an event's key is `title-venue`; keep it
  matching its `name` and `venue`). A scraped event comes back on the next
  scrape if the scraper still finds it, so fix the scraper if the cause is
  there.
- **A closed venue's history:** imported once with `"source": "archive"`. No
  scraper refreshes it, and the stale check skips it.
- **A renamed venue:** the venue name is the key in `<region>_events.json` and in
  each event's id (`title-venue`), and must match `<region>_venues.json`. Change
  all of those together, or the scraper will treat everything as new.
- **Phases** (current / future / past) are recomputed from the dates at the end
  of every run, and again in the browser on each visit, in the venue's local time
  zone (`docs/data/regions.json`). They only move forward.
