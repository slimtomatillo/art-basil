# Run with the project's Python (needs its dependencies): python -m unittest discover -s tests
#
# The ZenRows credit schedule (WEBSITE-83 / OPERATIONS.md): proxied venues refresh every 4 days,
# and their past-exhibition pages only on every second refresh. These tests cover the rules and
# that each scraper actually skips (or fetches) its past page. Nothing here touches the network
# or the event data files.
import datetime as dt
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
import main
import utils
from scrapers.la import norton_simon
from scrapers.sf import asian_art_museum, bampfa, cantor, de_young


class PastPagesDueTest(unittest.TestCase):
    def setUp(self):
        # A key must be set for the proxied rules to apply at all
        patcher = mock.patch.object(utils, 'ZENROWS_API_KEY', 'test-key')
        patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(setattr, utils, 'FORCE_PAST_PAGES', False)

    def test_dev_runs_always_get_everything(self):
        for offset in range(8):
            self.assertTrue(utils.past_pages_due('dev', dt.date(2026, 11, 3) + dt.timedelta(days=offset)))

    def test_no_proxy_key_means_direct_free_fetches_get_everything(self):
        with mock.patch.object(utils, 'ZENROWS_API_KEY', None):
            for offset in range(8):
                self.assertTrue(utils.past_pages_due('prod', dt.date(2026, 11, 3) + dt.timedelta(days=offset)))

    def test_a_venue_named_on_the_command_line_gets_everything(self):
        utils.FORCE_PAST_PAGES = True
        for offset in range(8):
            self.assertTrue(utils.past_pages_due('prod', dt.date(2026, 11, 3) + dt.timedelta(days=offset)))

    def test_refreshes_four_days_apart_alternate(self):
        # The venue's refresh days are 4 days apart, so past pages come on every second one
        start = dt.date(2026, 11, 3)
        for first_offset in range(4):             # whichever day of the cycle the venue refreshes on
            results = [utils.past_pages_due('prod', start + dt.timedelta(days=first_offset + 4 * i)) for i in range(12)]
            for before, after in zip(results, results[1:]):
                self.assertNotEqual(before, after, f"refreshes didn't alternate: {results}")
            self.assertEqual(sum(results), 6)

    def test_past_pages_are_pulled_about_every_eight_days_per_venue(self):
        start = dt.date(2026, 11, 3)
        due_days = [start + dt.timedelta(days=4 * i) for i in range(12)
                    if utils.past_pages_due('prod', start + dt.timedelta(days=4 * i))]
        gaps = {(b - a).days for a, b in zip(due_days, due_days[1:])}
        self.assertEqual(gaps, {8})

    def test_the_answer_is_the_same_all_day(self):
        day = dt.date(2026, 11, 3)
        self.assertEqual(utils.past_pages_due('prod', day), utils.past_pages_due('prod', day))


class RefreshGateTest(unittest.TestCase):
    NOW = dt.datetime(2026, 11, 7, 11, 0, 0)

    def due(self, age_hours):
        stamp = (self.NOW - dt.timedelta(hours=age_hours)).strftime('%Y-%m-%d %H:%M:%S')
        db = {'BAMPFA': {'a': {'last_updated': stamp}, 'b': {'last_updated': '2020-01-01 00:00:00'}}}
        with mock.patch.object(main, 'load_db', return_value=db):
            return main.proxy_refresh_due('sf', 'BAMPFA', now=self.NOW)

    def test_refresh_interval_is_four_days_with_twelve_hours_of_slack(self):
        self.assertEqual(main.PROXY_REFRESH_MIN_AGE, dt.timedelta(hours=84))

    def test_not_due_before_three_and_a_half_days(self):
        self.assertFalse(self.due(24))
        self.assertFalse(self.due(72))     # the next daily run after 3 days: not yet
        self.assertFalse(self.due(83))

    def test_due_once_it_is_four_days_old(self):
        self.assertTrue(self.due(85))
        self.assertTrue(self.due(96))      # the daily run 4 days later
        self.assertTrue(self.due(200))

    def test_due_when_there_is_no_data(self):
        with mock.patch.object(main, 'load_db', return_value={}):
            self.assertTrue(main.proxy_refresh_due('sf', 'BAMPFA', now=self.NOW))

    def test_uses_the_newest_event_not_the_oldest(self):
        # one event was last stamped in 2020, but another is only a day old: not due
        self.assertFalse(self.due(24))


class PastPageWiringTest(unittest.TestCase):
    """Each proxied scraper that has a past page fetches it only when it is due, and its
    current/upcoming pages always. fetch_and_parse returns None, so the scraper stops right
    after fetching and nothing is written."""

    def run_scraper(self, module, function_name, due, **kwargs):
        urls = []

        def fake_fetch(url, headers=None):
            urls.append(url)
            return None

        with mock.patch.object(module, 'fetch_and_parse', side_effect=fake_fetch), \
                mock.patch.object(module, 'past_pages_due', return_value=due):
            getattr(module, function_name)(env='prod', **kwargs)
        return urls

    def check(self, module, function_name, region, current_markers, past_marker):
        skipped = self.run_scraper(module, function_name, False, region=region)
        fetched = self.run_scraper(module, function_name, True, region=region)
        for marker in current_markers:
            self.assertTrue(any(marker in u for u in skipped), f"{marker} should always be fetched: {skipped}")
        self.assertFalse(any(past_marker in u for u in skipped), f"past page fetched when not due: {skipped}")
        self.assertTrue(any(past_marker in u for u in fetched), f"past page not fetched when due: {fetched}")

    def test_bampfa(self):
        self.check(bampfa, 'scrape_bampfa_exhibitions', 'sf', ['field_event_series_type_value=1'], '/exhibitions/past')

    def test_cantor(self):
        self.check(cantor, 'scrape_cantor_exhibitions', 'sf',
                   ['/exhibitions', '/upcoming-exhibitions'], '/past-exhibitions')

    def test_de_young_and_legion_of_honor(self):
        skipped = self.run_scraper(de_young, 'scrape_de_young_and_legion_of_honor', False, region='sf')
        fetched = self.run_scraper(de_young, 'scrape_de_young_and_legion_of_honor', True, region='sf')
        self.assertEqual(len(skipped), 2, skipped)                          # one current page per site
        self.assertFalse(any('/exhibitions/past' in u for u in skipped))
        self.assertEqual(len(fetched), 4, fetched)                          # current + past for each
        self.assertEqual(sum('/exhibitions/past' in u for u in fetched), 2)

    def test_norton_simon(self):
        self.check(norton_simon, 'scrape_norton_simon_exhibitions', 'la',
                   ['/exhibitions/current'], '/exhibitions/2020-2029')

    def test_asian_art_museum_past_events(self):
        skipped = self.run_scraper(asian_art_museum, 'scrape_asian_art_museum_past_events', False, region='sf')
        fetched = self.run_scraper(asian_art_museum, 'scrape_asian_art_museum_past_events', True, region='sf')
        self.assertEqual(skipped, [])
        self.assertEqual(fetched, ['https://exhibitions.asianart.org/past/'])   # and a failed fetch no longer crashes


class NamedVenueRunTest(unittest.TestCase):
    """`--venues <name>` fetches everything, past pages included; a normal run doesn't.
    write_summary=False skips everything after the scraper loop, so no data file is touched."""

    def run_main(self, selected_venues):
        seen = {}

        def fake_scraper(env='prod', region='sf'):
            seen['force'] = utils.FORCE_PAST_PAGES

        self.addCleanup(setattr, utils, 'FORCE_PAST_PAGES', False)
        with mock.patch.object(main, 'configure_logging'), \
                mock.patch.object(main, 'get_venue_scrapers',
                                  return_value=({'BAMPFA': fake_scraper}, {'BAMPFA': 'sf'})), \
                mock.patch.object(main, 'proxy_refresh_due', return_value=True), \
                mock.patch.object(utils, 'ZENROWS_API_KEY', 'test-key'):
            main.main(env='prod', selected_venues=selected_venues, write_summary=False)
        return seen['force']

    def test_named_venue_forces_past_pages(self):
        self.assertTrue(self.run_main(['BAMPFA']))

    def test_normal_run_does_not(self):
        self.assertFalse(self.run_main(None))


if __name__ == '__main__':
    unittest.main()


class SlowVenueTest(unittest.TestCase):
    NOW = dt.datetime(2026, 11, 15, 11, 0, 0)

    def due(self, venue, age_hours):
        stamp = (self.NOW - dt.timedelta(hours=age_hours)).strftime('%Y-%m-%d %H:%M:%S')
        db = {venue: {'a': {'last_updated': stamp}}}
        with mock.patch.object(main, 'load_db', return_value=db):
            return main.proxy_refresh_due('nyc', venue, now=self.NOW)

    def test_slow_venues_refresh_every_eight_days(self):
        self.assertFalse(self.due('Gagosian', 96))      # 4 days: the usual venues are due, this one is not
        self.assertFalse(self.due('Gagosian', 179))
        self.assertTrue(self.due('Gagosian', 181))      # 7.5 days (8 less 12 hours of slack)
        self.assertTrue(self.due('Gagosian', 192))

    def test_other_venues_stay_on_four_days(self):
        self.assertTrue(self.due('Brooklyn Museum', 96))

    def test_every_slow_venue_is_a_proxied_scraper_that_reads_no_past_pages(self):
        self.assertEqual([v for v in utils.PROXY_SLOW_VENUES if v not in main.PROXIED_VENUES], [])
        for venue in utils.PROXY_SLOW_VENUES:
            self.assertEqual(main.PROXIED_VENUES[venue], [venue])    # the stale check goes by the data's venue name

    def test_every_scraper_that_reads_a_proxied_site_is_on_the_schedule(self):
        # Gagosian Beverly Hills read gagosian.com through the proxy but was left out of PROXIED_VENUES,
        # so it ran every day (about 1,500 credits a month) until 2026-12
        import inspect
        import re
        venues, _ = main.get_venue_scrapers()
        # Not on the list because they gate the proxy themselves: Bartolini Gallery reads MarinArts.org (free) every day and
        # the county page (25 credits) only when that has nothing, on one day in eight (its own test checks the gate)
        own_gate = {'Bartolini Gallery'}
        missing = []
        for venue, scraper in venues.items():
            src = ''.join(inspect.getsource(inspect.getmodule(s)) for s in (scraper if isinstance(scraper, list) else [scraper]))
            hosts = [h for h in utils.PROXY_DOMAINS if re.search(r'//' + re.escape(h) + r'[/\'"]', src)]
            if hosts and venue not in main.PROXIED_VENUES and venue not in own_gate:
                missing.append((venue, hosts))
        self.assertEqual(missing, [])

    def test_gagosian_beverly_hills_refreshes_every_eight_days(self):
        self.assertEqual(utils.proxy_refresh_days('Gagosian Beverly Hills'), 8)

    def test_the_stale_check_waits_for_a_slow_venue(self):
        import scraper_health
        self.assertEqual(scraper_health.stale_after_days('Brooklyn Museum'), 7)
        self.assertEqual(scraper_health.stale_after_days('Gagosian'), 11)


class SharedFetchTest(unittest.TestCase):
    """Gagosian's New York and Beverly Hills scrapers read the same two proxied pages: they run on the same days
    (main.PROXY_SHARED_FETCH) and the second reads the pages from the run's cache (utils.PROXY_PAGE_CACHE)."""
    URL = 'https://gagosian.com/exhibitions/'

    def setUp(self):
        for name, value in (('ZENROWS_API_KEY', 'test-key'), ('PROXY_EXHAUSTED', False)):
            patcher = mock.patch.object(utils, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.addCleanup(setattr, utils, 'PROXY_PAGE_CACHE', None)

    def fetch_twice(self):
        page = mock.Mock(status_code=200, content=b'<html><title>Exhibitions</title><body>shows</body></html>',
                         text='', headers={})
        with mock.patch.object(utils, '_proxy_get', return_value=page) as proxy_get:
            first, second = utils.fetch_and_parse(self.URL), utils.fetch_and_parse(self.URL)
        self.assertEqual(first.title.get_text(), 'Exhibitions')
        self.assertEqual(second.title.get_text(), 'Exhibitions')
        return proxy_get.call_count

    def test_a_run_fetches_a_proxied_page_once(self):
        utils.PROXY_PAGE_CACHE = {}
        self.assertEqual(self.fetch_twice(), 1)

    def test_without_a_run_every_call_fetches(self):
        utils.PROXY_PAGE_CACHE = None
        self.assertEqual(self.fetch_twice(), 2)

    def test_a_failed_fetch_is_not_kept(self):
        utils.PROXY_PAGE_CACHE = {}
        refused = mock.Mock(status_code=403, content=b'', text='blocked', headers={})
        refused.raise_for_status.side_effect = utils.requests.HTTPError('403')
        with mock.patch.object(utils, '_proxy_get', return_value=refused):
            self.assertIsNone(utils.fetch_and_parse(self.URL))
        self.assertEqual(utils.PROXY_PAGE_CACHE, {})

    def due_this_run(self, due_venues, asks):
        decided = {}
        with mock.patch.object(main, 'proxy_refresh_due', side_effect=lambda region, venue: venue in due_venues):
            return [main.proxy_due_this_run(region, venue, decided) for region, venue in asks]

    def test_both_run_when_either_is_due(self):
        asks = [('la', 'Gagosian Beverly Hills'), ('nyc', 'Gagosian')]
        self.assertEqual(self.due_this_run({'Gagosian'}, asks), [True, True])
        self.assertEqual(self.due_this_run({'Gagosian Beverly Hills'}, asks), [True, True])
        self.assertEqual(self.due_this_run(set(), asks), [False, False])

    def test_the_answer_holds_for_the_whole_run(self):
        # Beverly Hills runs first and makes its own data fresh; New York must still run
        decided, due = {}, {'Gagosian Beverly Hills'}
        with mock.patch.object(main, 'proxy_refresh_due', side_effect=lambda region, venue: venue in due):
            self.assertTrue(main.proxy_due_this_run('la', 'Gagosian Beverly Hills', decided))
            due.clear()
            self.assertTrue(main.proxy_due_this_run('nyc', 'Gagosian', decided))

    def test_other_venues_keep_their_own_schedule(self):
        self.assertEqual(self.due_this_run({'Gagosian'}, [('nyc', 'Brooklyn Museum')]), [False])

    def test_every_group_member_is_a_proxied_scraper_in_its_region(self):
        _, venue_to_region = main.get_venue_scrapers()
        for group in main.PROXY_SHARED_FETCH:
            for region, venue in group:
                self.assertIn(venue, main.PROXIED_VENUES)
                self.assertEqual(venue_to_region[venue], region)
