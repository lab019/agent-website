"""Acceptance (LIC-3995): the home's composer got back what 7b98e47 took out (rotating phrases, growing field, voice).

criterion -> test
c1 | the field at the end of the page is a growing textarea (#mini-q, rows=1) that the home's composer rules drive | HomeComposer::test_c1
c2 | the loader is the minimal snippet (key, inline, target): the phrases, rhythm, idle-only rule, look and status line come from the site key's configuration in the panel (LIC-4062) | tests/sdk/home.test.mjs
c3 | the rules (phrases only with the field empty and unfocused, growth up to 160 px, Enter sends, the mic only when voice is on) are proven in node | tests/sdk/home-composer.test.mjs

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
        self.assertRegex(form.group(1), r'<button class="mic-btn" type="button" id="mini-mic"[^>]*hidden')
        self.assertIn("resize:none", CSS)
        self.assertRegex(CSS, r"\.mini-composer textarea \{[^}]*max-height:160px")
        # on the phone the longest phrase wraps (three lines with the mic): room for them at rest
        self.assertRegex(CSS, r"(?s)max-width: ?640px\) \{.*?\.mini-composer textarea::placeholder \{ font-size:14px")
        self.assertRegex(CSS, r"(?s)max-width: ?640px\) \{.*?\.mini-composer textarea \{ min-height:76px")


if __name__ == "__main__":
    unittest.main()
