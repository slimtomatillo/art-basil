# Run with the project's Python (needs its dependencies): python -m unittest discover -s tests
import datetime as dt
import os
import sys
import unittest
from unittest import mock

from bs4 import BeautifulSoup

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from scrapers.tor import _common, a_space_gallery, royal_ontario_museum, trinity_square_video, xpace

TODAY = dt.date(2026, 12, 4)


def run(module, func, lines):
    """Run one scraper over a fake page made of these lines; returns {name: stored event}."""
    page = BeautifulSoup('<main>' + ''.join(f'<p>{l}</p>' for l in lines) + '</main>', 'html.parser')
    stored = []
    with mock.patch.object(module, 'fetch_and_parse', lambda url, headers=None: page), \
            mock.patch.object(module, 'region_today', lambda region: TODAY, create=True), \
            mock.patch.object(_common, 'region_today', lambda region: TODAY), \
            mock.patch.object(_common, 'process_event', lambda details, region: stored.append(details)):
        getattr(module, func)(env='prod')
    return {e['name']: e for e in stored}


class RoyalOntarioMuseumTest(unittest.TestCase):
    def test_dated_shows_are_read_and_undated_installations_and_month_only_openings_are_skipped(self):
        events = run(royal_ontario_museum, 'scrape_royal_ontario_museum', [
            'Current Exhibitions', 'Featured exhibition', 'Psychedelics', 'Art. Culture. Science.', 'Until January 03, 2027',
            'Exhibition', 'Wildlife Photographer of the Year 2026', 'Until February 28, 2027',
            'Exhibition', 'Crawford Lake', 'Layers in Time', 'Until March 29, 2027',
            'Exhibition', 'Raptors', 'Fierce & Feathered Dinosaurs', 'Opens December 19, 2026',
            'Installation', 'Cloudscape', 'Installation', 'Bethlehem Bride',
            'Upcoming Exhibitions', 'Exhibition', 'This Land', 'The Group of Seven and Their Contemporaries',
            'Opens January 24, 2027', 'Exhibition', 'Indian Ocean', 'Monsoon Worlds', 'Opens April 2027',
            'Exhibition', 'This Land', 'The Group of Seven and Their Contemporaries', 'Opens January 24, 2027'])
        self.assertEqual(sorted(events), ['Psychedelics: Art. Culture. Science.',
                                          'This Land: The Group of Seven and Their Contemporaries',
                                          'Wildlife Photographer of the Year 2026'])
        self.assertEqual(events['Wildlife Photographer of the Year 2026']['dates'], {'start': None, 'end': dt.date(2027, 2, 28)})
        self.assertEqual(events['This Land: The Group of Seven and Their Contemporaries']['phase'], 'future')


class TrinitySquareVideoTest(unittest.TestCase):
    def test_a_run_over_two_lines_is_read_and_a_finished_show_is_dropped(self):
        events = run(trinity_square_video, 'scrape_trinity_square_video', [
            'Exhibitions', 'Paying Respects by Jessica Wu', 'November 14, 2026 12:00 pm-', 'January 16, 2027 5:00 pm',
            'Location: Main hallway', 'CONTACT by Anika Iyer', 'September 25, 2026 12:00 pm-', 'November 6, 2026 6:00 pm'])
        self.assertEqual(list(events), ['Paying Respects by Jessica Wu'])
        self.assertEqual(events['Paying Respects by Jessica Wu']['dates'], {'start': dt.date(2026, 11, 14), 'end': dt.date(2027, 1, 16)})


class XpaceTest(unittest.TestCase):
    def test_a_solo_show_is_named_with_its_artist_and_a_group_show_keeps_its_title(self):
        events = run(xpace, 'scrape_xpace', [
            'Eileen Gray on the Beach', 'Jamie Lipson', 'October 31, 2026 -', 'December 12, 2026',
            'CURRENTS: A Reflection On The Electric Gallery', 'Adam Basanta, Zubin Isaac and Xuan Ye',
            'October 31, 2026 -', 'December 12, 2026', 'Check back soon for upcoming events!'])
        self.assertEqual(sorted(events), ['CURRENTS: A Reflection On The Electric Gallery',
                                          'Eileen Gray on the Beach: Jamie Lipson'])


class ASpaceGalleryTest(unittest.TestCase):
    def test_the_space_line_is_not_part_of_the_name(self):
        events = run(a_space_gallery, 'scrape_a_space_gallery', [
            'Current Programming', 'ARK/I’VE', 'Mani Mazinani', 'A Space Main Gallery, A Space Windows',
            'November 27, 2026 – February 2, 2027', 'Opening Reception November 28, 2026, 6:00 pm–8:00 pm'])
        self.assertEqual(list(events), ['ARK/I’VE: Mani Mazinani'])


if __name__ == '__main__':
    unittest.main()
