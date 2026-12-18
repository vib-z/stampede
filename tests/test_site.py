"""The site can link to a verified launch without advertising one in advance."""
import unittest
from html.parser import HTMLParser
from pathlib import Path

PAGE = Path(__file__).resolve().parents[1] / 'site' / 'index.html'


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
        page = PAGE.read_text()
        before = LaunchLink()
        before.feed(page)
        self.assertEqual(before.links, [])
        url = 'https://www.producthunt.com/posts/example'
        after = LaunchLink()
        after.feed(page.replace('<!--' + before.template + '-->', before.template.replace('POST_URL', url)))
        self.assertEqual(after.links, [(url, 'Discuss on Product Hunt')])
