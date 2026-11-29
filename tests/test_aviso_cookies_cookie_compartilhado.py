"""Acceptance LIC-3839: the website cookie notice stores the choice in the `lab019_consent` cookie of the whole
lab019.ai domain (same contract as the app's notice), uses the approved text, and the policy describes the notice
as the way to authorize Meta, in both languages.

criterion -> test
c1 | approved PT text and its EN equivalent in the notice | CookieNotice::test_c1_texts
c2 | choice is the shared cookie (name, value format, domain, lifetime), not localStorage | CookieNotice::test_c2_shared_cookie_contract
c3 | only the current text version counts; copies that disagree count as unanswered | CookieNotice::test_c3_version_and_fail_closed
c4 | policy: section 10 says one choice serves site and app, in PT and EN | CookieNotice::test_c4_policy_section_10
c5 | policy: Meta is authorized by the cookie notice, withdrawn also by clearing cookies | CookieNotice::test_c5_policy_meta_section

Stdlib only.
"""
import re
import unittest
from pathlib import Path

SITE = Path(__file__).resolve().parent.parent / "site"
JS = (SITE / "assets" / "analytics.js").read_text(encoding="utf-8")


def _text(page: str) -> str:
    html = (SITE / page / "index.html").read_text(encoding="utf-8")
    html = re.sub(r"<[^>]+>", " ", html)
    return re.sub(r"\s+", " ", html)


class CookieNotice(unittest.TestCase):
    def test_c1_texts(self):
        self.assertIn(
            "Usamos cookies de análise e marketing (Google, Meta e Microsoft) para medir o site e nossos anúncios, "
            "inclusive avisar a Meta quando um anúncio leva a um cadastro.",
            JS,
        )
        self.assertIn(
            "We use analytics and marketing cookies (Google, Meta and Microsoft) to measure the site and our ads, "
            "including telling Meta when an ad leads to a sign-up.",
            JS,
        )

    def test_c2_shared_cookie_contract(self):
        self.assertIn("CONSENT_COOKIE = 'lab019_consent'", JS)
        self.assertIn("CONSENT_TEXT_VERSION = '2026-11-29'", JS)
        self.assertIn("CONSENT_MAX_AGE = 15552000", JS)
        self.assertIn("encodeURIComponent(choice + '|' + CONSENT_TEXT_VERSION)", JS)
        self.assertIn("SameSite=Lax; Secure", JS)
        self.assertIn("; Domain=.lab019.ai", JS)
        self.assertNotIn("localStorage", JS)

    def test_c3_version_and_fail_closed(self):
        self.assertIn("stored.version === CONSENT_TEXT_VERSION", JS)
        self.assertIn("copies[i] !== copies[0]", JS)
        self.assertIn("decodeURIComponent(copies[0])", JS)

    def test_c4_policy_section_10(self):
        pt = _text("privacidade")
        self.assertIn("uma escolha vale para o site e para o app", pt)
        self.assertIn("cookie do domínio lab019.ai por 180 dias", pt)
        en = _text("en/privacy")
        self.assertIn("one choice applies to both the website and the app", en)
        self.assertIn("cookie of the lab019.ai domain for 180 days", en)

    def test_c5_policy_meta_section(self):
        pt = _text("privacidade")
        self.assertIn("no site ou nas páginas de cadastro e entrada do app", pt)
        self.assertNotIn("caixa opcional", pt)
        en = _text("en/privacy")
        self.assertIn("on the website or on the app's sign-up and login pages", en)
        self.assertNotIn("optional box", en)


if __name__ == "__main__":
    unittest.main()
