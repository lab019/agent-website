"""The cookie notice is visible on every page that loads it.

analytics.js injects the notice (`.consent-banner`) into every page, but its look lives in the page's CSS. The home
was rebuilt on its own stylesheet (home.css, without styles.css) and the notice fell unstyled at the very bottom of a
~10,000 px page: almost nobody saw it, so almost nobody accepted, and GA4, the Meta Pixel and Clarity barely loaded
there. Each page that loads analytics.js must load a local stylesheet that pins the notice to the viewport.

criterion -> test
Every HTML page with analytics.js loads a local CSS where .consent-banner is position:fixed | CookieNoticeStyle::test_every_page_pins_the_notice
The home in particular (the page that broke)                                                | CookieNoticeStyle::test_home_pins_the_notice

Stdlib only.
"""
import re
import unittest
from pathlib import Path

SITE = Path(__file__).resolve().parent.parent / "site"


def _pins_notice(page: Path) -> bool:
    html = page.read_text(encoding="utf-8")
    for href in re.findall(r'<link[^>]+rel="stylesheet"[^>]+href="([^"]+\.css)"', html) + re.findall(
        r'<link[^>]+href="([^"]+\.css)"[^>]+rel="stylesheet"', html
    ):
        if href.startswith("http"):
            continue
        css_path = (SITE / href.lstrip("/")) if href.startswith("/") else (page.parent / href)
        if not css_path.resolve().is_file():
            continue
        css = css_path.read_text(encoding="utf-8")
        rule = re.search(r"\.consent-banner\s*\{([^}]*)\}", css)
        if rule and re.search(r"position\s*:\s*fixed", rule.group(1)):
            return True
    return False


class CookieNoticeStyle(unittest.TestCase):
    def test_every_page_pins_the_notice(self):
        pages = [p for p in SITE.rglob("*.html") if "analytics.js" in p.read_text(encoding="utf-8")]
        self.assertGreater(len(pages), 5)
        missing = [str(p.relative_to(SITE)) for p in pages if not _pins_notice(p)]
        self.assertEqual(missing, [], f"pages whose CSS does not pin .consent-banner: {missing}")

    def test_home_pins_the_notice(self):
        self.assertTrue(_pins_notice(SITE / "index.html"))

    def test_notice_reserves_its_space_while_open(self):
        # Adversarial review of #55: pinned at the bottom, the notice covered the home's chat composer (send button
        # included) in chat mode. While it is open, analytics.js tells the page how much room it takes, and drops it
        # when the visitor answers.
        js = (SITE / "assets" / "analytics.js").read_text(encoding="utf-8")
        self.assertIn("root.classList.add('has-consent')", js)
        self.assertIn("root.style.setProperty('--consent-h'", js)
        self.assertIn("root.classList.remove('has-consent')", js)
        self.assertIn("root.style.removeProperty('--consent-h')", js)

    def test_home_lifts_what_is_pinned_at_the_bottom(self):
        css = (SITE / "assets" / "home.css").read_text(encoding="utf-8")
        for selector in (".has-consent .stage.is-chat", ".has-consent .panel", ".has-consent .fab.is-low"):
            rule = re.search(re.escape(selector) + r"\s*\{([^}]*)\}", css)
            self.assertIsNotNone(rule, selector)
            self.assertIn("var(--consent-h)", rule.group(1), selector)


if __name__ == "__main__":
    unittest.main()
