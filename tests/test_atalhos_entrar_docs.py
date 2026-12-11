"""Endereços curtos /entrar e /docs: visitantes digitavam lab019.ai/entrar e lab019.ai/docs e caíam no 404
(visto no Clarity em 11/12/2026). As duas rotas redirecionam para o app e para a documentação, sem indexar.

Stdlib only; HTML lido com HTMLParser.
"""
import unittest
from html.parser import HTMLParser
from pathlib import Path

SITE = Path(__file__).resolve().parent.parent / "site"
ROUTES = {"entrar": "https://app.lab019.ai/", "docs": "https://docs.lab019.ai/"}


class Head(HTMLParser):
    def __init__(self):
        super().__init__()
        self.meta = []
        self.links = []
        self.title = ""
        self._t = False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "meta":
            self.meta.append(a)
        elif tag == "a":
            self.links.append(a.get("href"))
        self._t = tag == "title"

    def handle_data(self, data):
        if self._t:
            self.title += data

    def handle_endtag(self, tag):
        self._t = False


def parse(route):
    h = Head()
    h.feed((SITE / route / "index.html").read_text(encoding="utf-8"))
    return h


class Atalhos(unittest.TestCase):
    def test_route_redirects_to_destination(self):
        for route, dest in ROUTES.items():
            h = parse(route)
            refresh = [m for m in h.meta if (m.get("http-equiv") or "").lower() == "refresh"]
            self.assertEqual(len(refresh), 1, route)
            self.assertEqual(refresh[0]["content"], "0; url=" + dest, route)
            self.assertIn(dest, h.links, route)

    def test_route_is_not_indexed_and_not_404(self):
        for route in ROUTES:
            h = parse(route)
            robots = [m for m in h.meta if m.get("name") == "robots"]
            self.assertEqual([m.get("content") for m in robots], ["noindex"], route)
            self.assertNotIn("não encontrada", h.title.lower(), route)

    def test_routes_stay_out_of_sitemap(self):
        xml = (SITE / "sitemap.xml").read_text(encoding="utf-8")
        for route in ROUTES:
            self.assertNotIn("lab019.ai/%s/" % route, xml)


if __name__ == "__main__":
    unittest.main()
