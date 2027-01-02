# Manna Gallery: two solo shows on one page, dates with an en dash. No network, no data.
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from scrapers.sf import manna_gallery as manna

MARKER = 'Manna Gallery presents'
ABOUT = ', a solo exhibition of new work. ' + 'In drawings, the artist explores perception and memory. ' * 2
RUN = 'January 9 \u2013 February 20, 2027'


class MannaShowsTest(unittest.TestCase):
    def test_two_solo_shows_are_each_read(self):
        lines = [MARKER, 'Azurescens', MARKER, 'Azurescens', ABOUT, 'Azurescens', 'Erik Friedman', RUN,
                 MARKER, 'The Shape Of Blooming', MARKER, 'The Shape of Blooming', ABOUT, 'The Shape of Blooming', 'Elena Godina', RUN]
        shows = manna.read_shows(lines, MARKER)
        self.assertEqual([s[0] for s in shows], ['Erik Friedman: Azurescens', 'Elena Godina: The Shape of Blooming'])
        self.assertTrue(shows[0][2].startswith('Azurescens, a solo exhibition'))

    def test_a_single_show_keeps_its_title(self):
        shows = manna.read_shows([MARKER, 'Everything Must Go', 'Juried group show', 'November 6 - December 19, 2026'], MARKER)
        self.assertEqual(shows, [('Everything Must Go', 'November 6 - December 19, 2026', 'Juried group show')])

    def test_a_page_with_no_show_gives_nothing(self):
        self.assertEqual(manna.read_shows(['Coming up', 'See you in 2027!'], MARKER), [])


if __name__ == '__main__':
    unittest.main()
