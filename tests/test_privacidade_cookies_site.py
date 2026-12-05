"""Privacy policy vs. the tools the website loads after the cookie consent (GA4, Meta Pixel, Microsoft Clarity).

The GTM container loads those tools once the visitor accepts the banner (site/assets/analytics.js). Publishing a
tag the policy does not name would collect data without telling the visitor, so the policy must name each tool,
say it only loads after the consent, describe the data and the legal basis, list the website tools among the
recipients, and keep the masking promise true in the page itself.

criterion -> test
PT section 10 names GA4, Meta Pixel and Clarity, after consent, with masking of forms and chat | CookiesSection::test_pt_names_every_tool
EN section 10 says the same                                                                   | CookiesSection::test_en_names_every_tool
PT/EN section 2 lists the website-visit data; section 3 gives consent as its legal basis      | CookiesSection::test_data_and_legal_basis_cover_site_visits
PT/EN section 5 lists the website tools as recipients, only after the consent                 | CookiesSection::test_recipients_table_lists_site_tools
The home chat (conversation and every composer) is masked for Clarity in the page itself      | CookiesSection::test_home_chat_is_masked_for_clarity
Guard: the banner text the visitor accepts still announces "análise e marketing"               | CookiesSection::test_banner_still_announces_analytics_and_marketing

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
            "campos de formulário e as conversas no chat do site ficam mascarados e não são gravados",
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
            "form fields and the conversations in the website chat are masked and not recorded",
            "outside Brazil",
        ):
            self.assertIn(needle, t, needle)

    def test_data_and_legal_basis_cover_site_visits(self):
        self.assertIn("Visitas ao site lab019.ai (só se você aceitar os cookies)", _section("privacidade", "dados"))
        self.assertIn("Visits to the lab019.ai website (only if you accept cookies)", _section("en/privacy", "data"))
        pt = _section("privacidade", "bases")
        self.assertIn("Medir visitas e anúncios do site lab019.ai", pt)
        self.assertIn("dado no aviso de cookies", pt)
        en = _section("en/privacy", "bases")
        self.assertIn("Measure visits and ads on the lab019.ai website", en)
        self.assertIn("given in the cookie notice", en)

    def test_recipients_table_lists_site_tools(self):
        pt = _section("privacidade", "compartilhamento")
        self.assertIn("Ferramentas de análise e anúncios do site lab019.ai (Google, Meta e Microsoft)", pt)
        self.assertIn("só depois do seu aceite no aviso de cookies", pt)
        self.assertIn("conforme as políticas de privacidade delas", pt)
        en = _section("en/privacy", "sharing")
        self.assertIn("Analytics and advertising tools on the lab019.ai website (Google, Meta and Microsoft)", en)
        self.assertIn("only after you accept the cookie notice", en)
        self.assertIn("under their own privacy policies", en)

    def test_home_chat_is_masked_for_clarity(self):
        html = (SITE / "index.html").read_text(encoding="utf-8")
        # Every element that shows or takes what the visitor types or says: the area of the embedded widget (the
        # conversation, typed or spoken; the widget masks its own message field too) and the closing-call field.
        for element_id in ("conversa-lab019", "mini"):
            tag = re.search(rf'<[a-z]+\b[^>]*\bid="{element_id}"[^>]*>', html)
            self.assertIsNotNone(tag, element_id)
            self.assertIn('data-clarity-mask="True"', tag.group(0), element_id)

    def test_banner_still_announces_analytics_and_marketing(self):
        js = (SITE / "assets" / "analytics.js").read_text(encoding="utf-8")
        self.assertIn("Usamos cookies de análise e marketing", js)
        self.assertIn("We use analytics and marketing cookies", js)
        self.assertIn("/privacidade/", js)
        self.assertIn("/en/privacy/", js)


if __name__ == "__main__":
    unittest.main()
