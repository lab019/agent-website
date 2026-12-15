"""A home leva à demonstração com o site da empresa (agente-rapido.lab019.chat).

criterion -> test
c1 | logo abaixo do subtítulo, um link "Veja com o site da sua empresa" para a demonstração, com UTMs do site | DemoAgenteRapido::test_c1_link_under_the_hero
c2 | o clique vira o evento demo_click, nunca cta_click (não conta como Lead nem como cadastro) | DemoAgenteRapido::test_c2_click_is_its_own_event

Stdlib only.
"""
import re
import unittest
from pathlib import Path

SITE = Path(__file__).resolve().parent.parent / "site"
HOME = (SITE / "index.html").read_text(encoding="utf-8")
ANALYTICS = (SITE / "assets" / "analytics.js").read_text(encoding="utf-8")

URL = "https://agente-rapido.lab019.chat/?utm_source=lab019-site&amp;utm_medium=cta&amp;utm_campaign=agente-rapido"


class DemoAgenteRapido(unittest.TestCase):
    def test_c1_link_under_the_hero(self):
        hero = re.search(r'<div class="hero-copy">(.*?)<div class="qr-pop"', HOME, re.S).group(1)
        demo = re.search(r'<p class="hero-demo"><a href="([^"]+)">(.*?)<svg\b', hero, re.S)
        self.assertTrue(demo, "o link fica dentro do hero")
        self.assertEqual(demo.group(1), URL)
        self.assertEqual(demo.group(2), "Veja com o site da sua empresa")
        self.assertLess(hero.index('class="hero-sub"'), hero.index('class="hero-demo"'))
        self.assertNotIn("data-signup", demo.group(0))  # não é o cadastro

    def test_c2_click_is_its_own_event(self):
        branch = re.search(r"a\.hostname === 'agente-rapido\.lab019\.chat'\) \{(.*?)\n      \}", ANALYTICS, re.S)
        self.assertTrue(branch)
        code = re.sub(r"//[^\n]*", "", branch.group(1))
        self.assertIn("event: 'demo_click'", code)
        self.assertNotIn("cta_click", code)


if __name__ == "__main__":
    unittest.main()
