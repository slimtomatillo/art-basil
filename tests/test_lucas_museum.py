# Run with the project's Python (needs its dependencies): python -m unittest discover -s tests
#
# Lucas Museum of Narrative Art (WEBSITE-157): the galleries are read from the museum's press release and Featured
# Galleries page. The fixtures are trimmed copies of their markup captured on 2026-12-04. No network.
import datetime as dt
import json
import os
import sys
import unittest
from unittest import mock

from bs4 import BeautifulSoup

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
import main
from scrapers.la import lucas_museum as lucas
from scrapers.tor import _common

TODAY = dt.date(2026, 12, 4)
PRESS = ('<main><p>Installed across more than 30 galleries.<br><br><strong>Exhibitions include:</strong><br><br>'
         '<strong>Architecture </strong>– the innovative designs that inspired the architectural vision of the museum</p>'
         '<p><strong>Children\'s stories</strong> – illustrations of children’s literature by Beatrix Potter, '
         'Jacob Lawerence, and more<br><br>'
         '<strong>Cinema </strong>– a selection of production designs, props, and costumes from the Lucas Archives<br><br>'
         '<strong>Comics • Graphic Stories</strong> – a showcase of the museum’s deep holdings of comics<br><br>'
         '<strong>History</strong> – paintings, prints, and illustrations telling the stories of historical events<br><br>'
         '<strong>Narrative Forms</strong> – galleries of Adventure, Fantasy, Romance, and Science Fiction<br><br>'
         '<strong>Everyday Life</strong> – visual stories about Childhood, Community, Family and Work</p></main>')
PICTURE = 'https://lucasmuseum.org/media/abc/jimlee-futurestate.jpg?crop=5'
TEASER = (f'<main><div id="comics"><img src="" alt=""><img src="{PICTURE}"></div><div id="childrens-stories"></div>'
          '<div id="history"><img src="/media/relative.jpg"></div>'
          '<div id="fantasy"><img src="https://lucasmuseum.org/media/fantasy.jpg"></div>'
          '<div id="community"><img src="https://lucasmuseum.org/media/community.jpg"></div></main>')


def run(press=PRESS, teaser=TEASER):
    stored = []

    def fake_fetch(url, headers=None):
        html = {lucas.PRESS_URL: press, lucas.GALLERIES_URL: teaser}.get(url)
        return BeautifulSoup(html, 'html.parser') if html else None

    with mock.patch.object(lucas, 'fetch_and_parse', side_effect=fake_fetch), \
            mock.patch.object(_common, 'region_today', return_value=TODAY), \
            mock.patch.object(_common, 'process_event', side_effect=lambda d, r: stored.append(d)):
        lucas.scrape_lucas_museum(env='prod')
    return {e['name']: e for e in stored}


class LucasMuseumTest(unittest.TestCase):
    def test_six_galleries_are_listed_as_ongoing_from_the_opening_day(self):
        events = run()
        self.assertEqual(sorted(events), ["Children's Stories", 'Cinema and the Lucas Archives', 'Comics and Graphic Stories',
                                          'Everyday Life', 'History', 'Narrative Forms'])      # not Architecture
        show = events['Comics and Graphic Stories']
        self.assertEqual(show['venue'], 'Lucas Museum of Narrative Art')
        self.assertEqual(show['phase'], 'current')
        self.assertTrue(show['ongoing'])
        self.assertEqual(show['dates'], {'start': dt.date(2026, 9, 22), 'end': None})
        self.assertIn('museum', show['tags'])

    def test_descriptions_come_from_the_press_release_with_a_capital_a_full_stop_and_typos_fixed(self):
        events = run()
        self.assertEqual(events['Cinema and the Lucas Archives']['description'],
                         'A selection of production designs, props, and costumes from the Lucas Archives.')
        self.assertIn('Jacob Lawrence,', events["Children's Stories"]['description'])             # "Lawerence" in the source

    def test_illustration_is_tagged_on_the_comics_and_children_s_galleries_only(self):
        events = run()
        self.assertEqual({n for n, e in events.items() if 'illustration' in e['tags']},
                         {'Comics and Graphic Stories', "Children's Stories"})

    def test_each_gallery_links_to_its_section_and_takes_the_first_real_picture(self):
        events = run()
        comics = events['Comics and Graphic Stories']
        self.assertEqual(comics['links'][0], {'link': 'https://lucasmuseum.org/teaser#comics', 'description': 'Event Page'})
        self.assertEqual([l['link'] for l in comics['links'] if l['description'] == 'Image'], [PICTURE])   # not the empty src
        self.assertEqual(events['Everyday Life']['links'][0]['link'], 'https://lucasmuseum.org/teaser#community')
        self.assertEqual(events['Cinema and the Lucas Archives']['links'][0]['link'], lucas.ARCHIVES_URL)
        self.assertEqual(len(events["Children's Stories"]['links']), 1)           # a section with no picture
        self.assertEqual(len(events['History']['links']), 1)                      # a relative src is not used

    def test_galleries_are_still_listed_if_the_pictures_page_is_down(self):
        self.assertEqual(len(run(teaser='')), 6)

    def test_a_gallery_the_press_release_no_longer_names_is_skipped_and_nothing_is_stored_if_it_is_down(self):
        self.assertNotIn('History', run(PRESS.replace('<strong>History</strong>', '<strong>Past</strong>')))
        self.assertEqual(run(press=''), {})


class RegistrationTest(unittest.TestCase):
    def test_registered_unproxied_and_has_an_address_coordinates_and_an_admission_record(self):
        scrapers, _ = main.get_venue_scrapers(selected_regions=['la'])
        self.assertIn(lucas.VENUE, scrapers)
        self.assertNotIn(lucas.VENUE, main.PROXIED_VENUES)
        data = os.path.join(os.path.dirname(__file__), '../docs/data')
        with open(os.path.join(data, 'la_venues.json')) as f:
            self.assertIn('90037', json.load(f)[lucas.VENUE])
        with open(os.path.join(data, 'venue_coordinates.json')) as f:
            self.assertIn(lucas.VENUE, json.load(f)['la'])
        with open(os.path.join(data, 'venue_admission.json')) as f:
            self.assertEqual(json.load(f)['la'][lucas.VENUE]['admission'], 'paid')


if __name__ == '__main__':
    unittest.main()
