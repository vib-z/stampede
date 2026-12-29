"""The landing pages and the local screen editor."""
import re
import unittest
from html.parser import HTMLParser
from pathlib import Path

SITE = Path(__file__).resolve().parents[1] / 'site'


class LaunchLink(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []
        self.in_link = False
        self.template = ''

    def handle_comment(self, text):
        if 'POST_URL' in text:
            self.template = text

    def handle_starttag(self, tag, attrs):
        if tag == 'a':
            href = dict(attrs).get('href', '')
            self.in_link = 'producthunt.com' in href
            if self.in_link:
                self.links.append((href, ''))

    def handle_data(self, text):
        if self.in_link:
            href, label = self.links[-1]
            self.links[-1] = href, label + text.strip()

    def handle_endtag(self, tag):
        if tag == 'a':
            self.in_link = False


class Site(unittest.TestCase):
    def test_product_hunt_link_before_and_after_launch(self):
        root = LaunchLink()
        root.feed((SITE / 'index.html').read_text())
        self.assertEqual(root.links, [])
        url = 'https://www.producthunt.com/posts/example'
        for variant in ('v1', 'v2'):
            with self.subTest(variant=variant):
                page = (SITE / variant / 'index.html').read_text()
                before = LaunchLink()
                before.feed(page)
                self.assertEqual(before.links, [])
                self.assertIn('POST_URL', before.template)
                after = LaunchLink()
                after.feed(page.replace('<!--' + before.template + '-->', before.template.replace('POST_URL', url)))
                self.assertEqual(after.links, [(url, 'Discuss on Product Hunt')])

    def test_screen_editor_assets_are_local(self):
        editor = SITE / 'screen'
        html = (editor / 'index.html').read_text()
        assets = re.findall(r'(?:src|srcset|href)="([^"]+)"', html)
        self.assertIn('screen.js', assets)
        self.assertIn('screen.css', assets)
        css = (editor / 'screen.css').read_text()
        for asset in assets + re.findall(r'url\(([^)]+)\)', css):
            self.assertTrue((editor / asset).is_file(), asset)
