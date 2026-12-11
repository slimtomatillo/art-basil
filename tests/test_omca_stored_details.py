import datetime as dt
import unittest

from scrapers.sf import omca

TODAY = dt.date(2026, 12, 10)


def show(link, start=None, end=None, ongoing=None):
    return {'dates': {'start': start, 'end': end}, 'ongoing': ongoing,
            'links': [{'link': link, 'description': 'Event Page'}]}


class StoredDetailsTest(unittest.TestCase):
    def known(self, *shows):
        return omca.stored_details({'Oakland Museum of California': dict(enumerate(shows))}, TODAY)

    def test_dated_and_ongoing_shows_are_not_read_again(self):
        got = self.known(show('a', '2026-09-18', '2027-03-01'), show('b', ongoing=True))
        self.assertEqual(got['a'], (dt.date(2026, 9, 18), dt.date(2027, 3, 1), False))
        self.assertEqual(got['b'], (None, None, True))

    def test_new_undated_and_nearly_closed_shows_are_read(self):
        got = self.known(show('undated'), show('closing', '2026-09-18', '2026-12-20'),
                         show('opening-only', '2027-01-15'))
        self.assertEqual(got, {})


if __name__ == '__main__':
    unittest.main()
