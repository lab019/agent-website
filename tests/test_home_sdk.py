"""Acceptance LIC-3777 / LIC-3899: the home's conversation is the platform's embedded widget, not a chat of its own.

criterion -> test (max 2 per criterion; the SDK itself is covered by tests/sdk/sdk.test.mjs, the home's loader by tests/sdk/home.test.mjs)
c3 | the home keeps its landmarks (stage, the widget's area, sections) and none of the old chat's elements or the mock's leftovers | Home::test_c3_home_has_the_landmarks_and_no_leftovers
c3 | links other pages use to reach the home sections still resolve | Home::test_c3_anchors_used_by_other_pages_exist
c5 | the home loads the embedded widget through home.js, with the site key from the meta tag, and no other chat code | Home::test_c5_home_loads_the_embedded_widget_and_not_chat_js
c5 | chat.js is gone (LIC-3778), the old chat files are gone (LIC-3899) and no page still loads them | Home::test_c5_old_chat_files_are_gone_and_no_page_loads_them

Stdlib only.
"""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
HOME = (SITE / "index.html").read_text(encoding="utf-8")
HOME_JS = (SITE / "assets" / "home.js").read_text(encoding="utf-8")


class Home(unittest.TestCase):
    def test_c3_home_has_the_landmarks_and_no_leftovers(self):
        for ident in ("stage", "conversa-lab019", "recursos", "preco"):
            self.assertRegex(HOME, rf'id="{ident}"', ident)
        for gone in ("feed", "composer", "panel", "fab", "voicebar", "consent", "chips", "minimize", "new-chat"):
            self.assertNotRegex(HOME, rf'id="{gone}"', gone)
        for leftover in ("mockbar", "limpo", "agente-aura.mp4</", "P-home"):
            self.assertNotIn(leftover, HOME + (SITE / "assets" / "home.css").read_text(encoding="utf-8"))

    def test_c3_anchors_used_by_other_pages_exist(self):
        wanted = set()
        for page in SITE.rglob("*.html"):
            if page == SITE / "index.html":
                continue
            wanted |= set(re.findall(r'href="(?:https://lab019\.ai)?/#([A-Za-z0-9_-]+)"', page.read_text(encoding="utf-8")))
        for ident in sorted(wanted):
            self.assertRegex(HOME, rf'id="{re.escape(ident)}"', f"home has no #{ident}")

    def test_c5_home_loads_the_embedded_widget_and_not_chat_js(self):
        self.assertIn('<script type="module" src="/assets/home.js"></script>', HOME)
        self.assertNotIn("chat.js", HOME)
        self.assertIn("https://app.lab019.ai/widget/v1/embed.js", HOME_JS)
        self.assertIn("'data-layout', 'inline'", HOME_JS)
        self.assertIn("`#${AREA_ID}`", HOME_JS)
        self.assertNotIn("/sdk/v1/lab019.js", HOME_JS)  # the home no longer builds its own chat on the SDK
        self.assertIn('name="lab019-widget-key"', HOME)

    def test_c5_old_chat_files_are_gone_and_no_page_loads_them(self):
        for name in ("chat.js", "home-controls.js", "turn-ids.js"):
            self.assertFalse((SITE / "assets" / name).exists(), name)
            for page in SITE.rglob("*.html"):
                self.assertNotIn(name, page.read_text(encoding="utf-8"), page.name)


if __name__ == "__main__":
    unittest.main()
