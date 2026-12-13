"""Acceptance (LIC-3995): the home's composer got back what 7b98e47 took out (rotating phrases, growing field, voice).

criterion -> test
c1 | the field at the end of the page is a growing textarea (#mini-q, rows=1) that the home's composer rules drive | HomeComposer::test_c1
c2 | the loader hands the widget the rotating phrases, the idle-only rule, the growth cap and the voice channel | HomeComposer::test_c2 + tests/sdk/home.test.mjs
c3 | the rules (phrases only with the field empty and unfocused, growth up to 160 px, Enter sends) are proven in node | tests/sdk/home-composer.test.mjs

Stdlib only.
"""
import re
import unittest
from pathlib import Path

SITE = Path(__file__).resolve().parent.parent / "site"
HTML = (SITE / "index.html").read_text(encoding="utf-8")
CSS = (SITE / "assets" / "home.css").read_text(encoding="utf-8")
HOME = (SITE / "assets" / "home.js").read_text(encoding="utf-8")
COMPOSER = (SITE / "assets" / "home-composer.js").read_text(encoding="utf-8")


class HomeComposer(unittest.TestCase):
    def test_c1_closing_field_is_a_growing_textarea(self):
        form = re.search(r'<form class="mini-composer" id="mini"[^>]*>(.*?)</form>', HTML, re.S)
        self.assertTrue(form, "closing form")
        self.assertRegex(form.group(1), r'<textarea id="mini-q" rows="1"[^>]*aria-label="Descreva seu processo"')
        self.assertNotIn("<input", form.group(1).split("<button")[0])
        self.assertIn("resize:none", CSS)
        self.assertRegex(CSS, r"\.mini-composer textarea \{[^}]*max-height:160px")
        # on the phone the longest phrase wraps: two lines at rest
        self.assertRegex(CSS, r"(?s)max-width: ?640px\) \{.*?\.mini-composer textarea::placeholder \{ font-size:14px")
        self.assertRegex(CSS, r"(?s)max-width: ?640px\) \{.*?\.mini-composer textarea \{ min-height:calc\(2\.8em \+ 16px\)")

    def test_c2_loader_passes_the_composer_rules_and_the_page_wires_the_field(self):
        self.assertIn("composerAttributes()", HOME)
        self.assertIn("wireMiniField(document.getElementById('mini'), document.getElementById('mini-q'))", HOME)
        for attribute in ("data-placeholders", "data-placeholder-ms", "data-placeholder-idle", "data-composer-grow", "data-channels"):
            self.assertIn(attribute, COMPOSER)
        self.assertEqual(len(re.findall(r"^  '.*',$", COMPOSER.split("export const PLACEHOLDERS = [")[1].split("]")[0], re.M)), 5)


if __name__ == "__main__":
    unittest.main()
