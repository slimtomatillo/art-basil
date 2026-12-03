import json
import tempfile
import unittest
from pathlib import Path

import build_brand

ROOT = Path(build_brand.ROOT)
BRAND = json.loads((ROOT / 'brands' / 'peachtart.json').read_text(encoding='utf-8'))


class BuildBrandTest(unittest.TestCase):
    def build(self, files, brand=BRAND):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: __import__('shutil').rmtree(tmp, ignore_errors=True))
        src, dst = tmp / 'docs', tmp / 'out'
        for rel, text in files.items():
            p = src / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(text, encoding='utf-8')
        hits = build_brand.build(brand, src, dst)
        return dst, hits

    def test_renames_text_domain_and_storage_keys(self):
        dst, hits = self.build({
            'index.html': '<html><head><title>Art Basil</title><link rel="canonical" href="https://artbasil.info/"></head></html>',
            'a.js': "const K = 'artbasil.fx'; const H = ['artbasil.info', 'www.artbasil.info'];",
        })
        self.assertEqual(hits, [])
        html = (dst / 'index.html').read_text()
        self.assertIn('<title>Peach Tart</title>', html)
        self.assertIn('https://peachtart.com/', html)
        js = (dst / 'a.js').read_text()
        self.assertIn("'peachtart.fx'", js)
        self.assertIn("'www.peachtart.com'", js)

    def test_footer_drops_art_basel(self):
        dst, hits = self.build({
            'siteFooter.js': "const TEXT = 'Art Basil is an independent guide and isn\\'t affiliated with Art Basel or endorsed by any of the venues listed. ';"})
        self.assertEqual(hits, [])
        text = (dst / 'siteFooter.js').read_text()
        self.assertIn("Peach Tart is an independent guide and isn\\'t endorsed by any of the venues listed.", text)
        self.assertNotIn('Basel', text)

    def test_contact_email_and_form_key_are_swapped(self):
        dst, hits = self.build({'a.js': "const E = 'info.artbasil@gmail.com'; const K = '99b3fc37-d53f-44b8-a3ef-04ab91c3ed21'; // Art Basil",
                                'c.html': '<a href="mailto:info.artbasil@gmail.com">Contact</a>'})
        self.assertEqual(hits, [])
        text = (dst / 'a.js').read_text()
        self.assertIn("'hello@peachtart.com'", text)
        self.assertIn("'33e0dd86-db6f-43ee-ab18-2ec81dd3b556'", text)
        self.assertNotIn('99b3fc37', text)
        self.assertIn('mailto:hello@peachtart.com', (dst / 'c.html').read_text())

    def test_noindex_tag_and_header(self):
        dst, _ = self.build({'index.html': '<html><head><title>x</title></head></html>'}, dict(BRAND, noindex=True))
        self.assertIn('<meta name="robots" content="noindex">', (dst / 'index.html').read_text())
        self.assertIn('X-Robots-Tag: noindex', (dst / '_headers').read_text())
        off = dict(BRAND, noindex=False)
        dst2, _ = self.build({'index.html': '<html><head></head></html>'}, off)
        self.assertNotIn('noindex', (dst2 / 'index.html').read_text())
        self.assertFalse((dst2 / '_headers').exists())

    def test_findable_copy_gets_robots_and_sitemap(self):
        brand = dict(BRAND, noindex=False, site_url='https://peachtart.com')
        dst, _ = self.build({'index.html': '<head></head>', 'sf/index.html': '<head></head>', 'sf/venues.html': '<head></head>', '404.html': '<head></head>'}, brand)
        sitemap = (dst / 'sitemap.xml').read_text()
        for u in ['https://peachtart.com/', 'https://peachtart.com/sf/', 'https://peachtart.com/sf/venues']:
            self.assertIn(f'<loc>{u}</loc>', sitemap)
        self.assertNotIn('404', sitemap)
        robots = (dst / 'robots.txt').read_text()
        self.assertIn('Sitemap: https://peachtart.com/sitemap.xml', robots)
        self.assertNotIn('Disallow', robots)
        self.assertFalse((dst / '_headers').exists())

    def test_hidden_copy_has_no_sitemap(self):
        brand = dict(BRAND, noindex=True, site_url='https://peachtart.com')
        dst, _ = self.build({'index.html': '<head></head>'}, brand)
        self.assertFalse((dst / 'sitemap.xml').exists())

    def test_data_and_vendor_left_alone_except_whats_new(self):
        dst, hits = self.build({
            'data/sf_events.json': '{"x": "Art Basil"}',
            'vendor/lib.js': '// Art Basil',
            'data/whats_new.json': '[{"text": "Art Basil is new"}]',
        }, dict(BRAND, overlay={}))
        self.assertEqual(hits, [])
        self.assertIn('Art Basil', (dst / 'data/sf_events.json').read_text())
        self.assertIn('Art Basil', (dst / 'vendor/lib.js').read_text())
        self.assertIn('Peach Tart is new', (dst / 'data/whats_new.json').read_text())

    def test_leftover_old_name_is_reported(self):
        brand = dict(BRAND, replace=[['Art Basil', 'Peach Tart']], overlay={})
        _, hits = self.build({'x.html': '<p>Art Basel</p><p>art basil</p>'}, brand)
        self.assertEqual(len(hits), 2)

    def test_cname_dropped_and_images_overlaid(self):
        dst, _ = self.build({'CNAME': 'artbasil.info', 'index.html': '<head></head>', 'images/logo.svg': '<svg>old</svg>'})
        self.assertFalse((dst / 'CNAME').exists())
        self.assertIn('peach', (dst / 'images/logo.svg').read_text().lower())

    def test_google_analytics_is_off_on_the_copy(self):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: __import__('shutil').rmtree(tmp, ignore_errors=True))
        build_brand.build(BRAND, ROOT / 'docs', tmp / 'out')
        js = (tmp / 'out' / 'analytics.js').read_text()
        self.assertIn('const LIVE_HOSTS = [];', js)
        self.assertNotIn('artbasil', js)

    def test_old_repo_address_is_not_in_the_copy(self):
        dst, left = self.build({'index.html': "<head><script>const basePath = x ? '../' : 'https://raw.githubusercontent.com/slimtomatillo/art-basil/main/';</script></head>"})
        self.assertEqual(left, [])
        self.assertNotIn('art-basil', (dst / 'index.html').read_text())

    def test_hyphenated_old_name_is_reported(self):
        _, left = self.build({'page.html': 'see github.com/someone/art-basil'})
        self.assertEqual(len(left), 1)

    def test_copy_uses_fredoka_where_the_old_site_uses_bagel_fat_one(self):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: __import__('shutil').rmtree(tmp, ignore_errors=True))
        build_brand.build(BRAND, ROOT / 'docs', tmp / 'out')
        css = (tmp / 'out' / 'styles.css').read_text()
        self.assertNotIn('Bagel', css)
        self.assertIn("'Fredoka'", css)
        self.assertNotIn('Bagel', (tmp / 'out' / 'index.html').read_text())
        self.assertIn('family=Fredoka', (tmp / 'out' / 'index.html').read_text())
        self.assertIn('Bagel Fat One', (ROOT / 'docs' / 'styles.css').read_text())   # the original site is untouched

    def test_real_site_builds_clean(self):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: __import__('shutil').rmtree(tmp, ignore_errors=True))
        self.assertEqual(build_brand.build(BRAND, ROOT / 'docs', tmp / 'out'), [])


if __name__ == '__main__':
    unittest.main()
