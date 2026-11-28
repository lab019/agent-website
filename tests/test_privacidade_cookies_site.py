"""Privacy policy, section 10 (cookies): every tool the website loads after the cookie consent is named.

The GTM container loads GA4, the Meta Pixel and Microsoft Clarity once the visitor accepts the banner
(site/assets/analytics.js). Publishing a tag the policy does not name would collect data without telling
the visitor, so the policy must name each one, say it only loads after the consent, say Clarity masks
what is typed, and list the website tools among the processors (section 5), in both languages.

criterion -> test
PT section 10 names GA4, Meta Pixel and Clarity, after consent, with masking    | CookiesSection::test_pt_names_every_tool
EN section 10 says the same                                                     | CookiesSection::test_en_names_every_tool
PT/EN section 5 lists the website tools as processors, only after the consent   | CookiesSection::test_processors_table_lists_site_tools
The banner text the visitor accepts still says "análise e marketing"            | CookiesSection::test_banner_still_announces_analytics_and_marketing

Stdlib only.
"""
import re
import unittest
from pathlib import Path

SITE = Path(__file__).resolve().parent.parent / "site"


def _section(page: str, section_id: str) -> str:
    html = (SITE / page / "index.html").read_text(encoding="utf-8")
    m = re.search(rf'<section id="{section_id}">(.*?)</section>', html, re.S)
    assert m, f"{page}: section #{section_id} not found"
    text = re.sub(r"<[^>]+>", " ", m.group(1))
    return re.sub(r"\s+", " ", text)


class CookiesSection(unittest.TestCase):
    def test_pt_names_every_tool(self):
        t = _section("privacidade", "cookies")
        for needle in (
            "Google Tag Manager",
            "Google Analytics (GA4)",
            "Meta Pixel",
            "Meta Platforms",
            "Microsoft Clarity",
            "depois",
            "aceitar no banner",
            "fica mascarado e não é gravado",
            "fora do Brasil",
        ):
            self.assertIn(needle, t, needle)

    def test_en_names_every_tool(self):
        t = _section("en/privacy", "cookies")
        for needle in (
            "Google Tag Manager",
            "Google Analytics (GA4)",
            "Meta Pixel",
            "Meta Platforms",
            "Microsoft Clarity",
            "only after",
            "accept them in the consent banner",
            "is masked and not recorded",
            "outside Brazil",
        ):
            self.assertIn(needle, t, needle)

    def test_processors_table_lists_site_tools(self):
        pt = _section("privacidade", "compartilhamento")
        self.assertIn("Ferramentas de análise e anúncios do site lab019.ai (Google, Meta e Microsoft)", pt)
        self.assertIn("só depois do seu aceite no aviso de cookies", pt)
        en = (SITE / "en/privacy/index.html").read_text(encoding="utf-8")
        self.assertIn("Analytics and advertising tools on the lab019.ai website (Google, Meta and Microsoft)", en)
        self.assertIn("only after you accept the cookie notice", en)

    def test_banner_still_announces_analytics_and_marketing(self):
        js = (SITE / "assets" / "analytics.js").read_text(encoding="utf-8")
        self.assertIn("Usamos cookies de análise e marketing", js)
        self.assertIn("We use analytics and marketing cookies", js)
        self.assertIn("/privacidade/", js)
        self.assertIn("/en/privacy/", js)


if __name__ == "__main__":
    unittest.main()
