"""Acceptance (LIC-3874, decision 425): the site's WhatsApp and phone buttons use the Lab019 commercial account's
numbers, injected by the deploy from repo Variables; no number in the code, no fetch, and an unconfigured button
does not show.

criterion -> test
CA2 | numbers come from three meta tags, the deploy fills them, no fetch to any demo-line path | SiteLines::test_markup_reads_three_meta_tags_and_no_demo_line_remains
CA2 | the module never fetches | SiteLines::test_module_does_no_fetch_and_has_no_number
CA2 | the deploy injects the three optional vars (empty when unset) | DeployInjection::test_set_vars_are_injected / test_unset_vars_become_empty_content
CA2 | a non-E.164 number or a bad calls flag fails the deploy | DeployInjection::test_invalid_value_fails_the_deploy
CA2 | no real number in site/ | SiteLines::test_no_phone_number_in_site / test_tests_use_only_fake_numbers
CA2 | visibility per button | tests/sdk/site-lines.test.mjs

Fake numbers only (+5500000000000, +551100000000).  Stdlib only; the deploy step's shell is run on a temp copy of
site/index.html (a sed shim makes `sed -i` work on macOS).
"""
import os
import re
import shutil
import stat
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
ASSETS = SITE / "assets"
HOME = (SITE / "index.html").read_text(encoding="utf-8")
HOME_JS = (ASSETS / "home.js").read_text(encoding="utf-8")
HOME_CSS = (ASSETS / "home.css").read_text(encoding="utf-8")
MODULE_PATH = ASSETS / "site-lines.js"
DEPLOY = (ROOT / ".github" / "workflows" / "deploy.yml").read_text(encoding="utf-8")
STEP_NAME = "Inject public chat config"
FAKE_WHATSAPP = "+5500000000000"
FAKE_PHONE = "+551100000000"
META = {
    "PUBLIC_WHATSAPP_NUMBER": "lab019-whatsapp-number",
    "PUBLIC_PHONE_NUMBER": "lab019-phone-number",
    "PUBLIC_WHATSAPP_CALLS": "lab019-whatsapp-calls",
}


def _block() -> str:
    match = re.search(r'<nav class="try-ways".*?</nav>', HOME, re.S)
    assert match, "the site-lines block is missing from the home"
    return match.group(0)


def _step_script() -> str:
    """The `run:` shell of the 'Inject public chat config' step, dedented."""
    match = re.search(r"- name: " + STEP_NAME + r"\n(?:.*\n)*?        run: \|\n((?:          .*\n|\n)+)", DEPLOY)
    assert match, "step not found in deploy.yml"
    return "\n".join(line[10:] for line in match.group(1).split("\n"))


def _run_step(env: dict):
    """Runs the step on a temp copy of site/index.html as GitHub does (`bash -e`); returns (code, output, html)."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        (tmp / "site").mkdir()
        shutil.copy(SITE / "index.html", tmp / "site" / "index.html")
        bin_dir = tmp / "bin"
        bin_dir.mkdir()
        shim = bin_dir / "sed"  # GNU `sed -i` (CI) on a BSD sed (macOS)
        shim.write_text('#!/bin/bash\nif [ "$1" = "-i" ]; then shift; exec /usr/bin/sed -i "" "$@"; fi\nexec /usr/bin/sed "$@"\n')
        shim.chmod(shim.stat().st_mode | stat.S_IEXEC)
        full_env = {"PATH": f"{bin_dir}:{os.environ['PATH']}", "PUBLIC_WIDGET_KEY": "wgt_test", "PUBLIC_API_BASE": "https://api.example.test"}
        full_env.update(env)
        done = subprocess.run(["bash", "-e", "-c", _step_script()], cwd=tmp, env=full_env, capture_output=True, text=True)
        return done.returncode, done.stdout + done.stderr, (tmp / "site" / "index.html").read_text(encoding="utf-8")


def _meta(html: str, name: str):
    match = re.search(r'<meta name="' + name + r'" content="([^"]*)"', html)
    return match.group(1) if match else None


class SiteLines(unittest.TestCase):
    def test_markup_reads_three_meta_tags_and_no_demo_line_remains(self):
        for name in META.values():
            self.assertRegex(HOME, r'<meta name="' + name + r'" content="__PUBLIC_[A-Z_]+__"')
        self.assertEqual(_meta(HOME, "lab019-whatsapp-number"), "__PUBLIC_WHATSAPP_NUMBER__")
        self.assertEqual(_meta(HOME, "lab019-phone-number"), "__PUBLIC_PHONE_NUMBER__")
        self.assertEqual(_meta(HOME, "lab019-whatsapp-calls"), "__PUBLIC_WHATSAPP_CALLS__")
        block = _block()
        self.assertRegex(block, r'<a[^>]*data-site-line="whatsapp"')
        self.assertRegex(block, r'<a[^>]*data-site-line="whatsapp-call"')
        self.assertRegex(block, r'<a[^>]*data-site-line="call"')
        self.assertRegex(block, r'<[^>]*data-site-line="number"')
        self.assertNotIn("data-demo-line", HOME)
        self.assertIn("import { mountSiteLines } from './site-lines.js'", HOME_JS)
        self.assertIn("mountSiteLines(", HOME_JS)
        self.assertNotIn("demo-line", HOME_JS + HOME_CSS)
        self.assertFalse((ASSETS / "demo-line.js").exists(), "demo-line.js was renamed to site-lines.js")
        self.assertTrue(MODULE_PATH.exists())

    def test_module_does_no_fetch_and_has_no_number(self):
        self.assertTrue(MODULE_PATH.exists(), "site/assets/site-lines.js is missing")
        source = MODULE_PATH.read_text(encoding="utf-8")
        self.assertNotRegex(source, r"\bfetch\b")
        self.assertNotIn("/gateway/v1/public", source)
        self.assertNotIn("demo-line", source)
        self.assertNotIn("api.lab019.ai", source)
        self.assertRegex(source, r"lab019-whatsapp-number")
        self.assertRegex(source, r"lab019-phone-number")
        self.assertRegex(source, r"lab019-whatsapp-calls")

    def test_no_phone_number_in_site(self):
        for path in [p for p in SITE.rglob("*") if p.suffix in {".html", ".js", ".css", ".xml", ".txt", ".json"}]:
            text = path.read_text(encoding="utf-8", errors="ignore")
            self.assertNotRegex(text, r"\+55\s?\d{2}\s?9?\d{4}-?\d{4}", path)
            self.assertNotRegex(text, r"\+\d{10,15}", path)
            self.assertNotRegex(text, r"wa\.me/(call/)?\d", path)
            self.assertNotRegex(text, r'href="tel:', path)

    def test_tests_use_only_fake_numbers(self):
        for path in (ROOT / "tests").rglob("*"):
            if path.suffix not in {".py", ".mjs"}:
                continue
            for number in re.findall(r"\+\d{10,15}\b", path.read_text(encoding="utf-8")):
                self.assertRegex(number, r"^\+(5500|5511)0+$", f"{path}: {number} is not an obviously fake number")


    def test_c3_texts_are_pt_br_and_say_it_is_a_test_with_ai(self):
        block = _block()
        text = re.sub(r"<[^>]+>", " ", block)
        said = text + " " + " ".join(re.findall(r'aria-label="([^"]+)"', block))
        self.assertRegex(said, r"(?i)\btest(?:e|ar)\b")
        self.assertRegex(said, r"(?i)inteligência artificial|\bIA\b")
        self.assertRegex(block, r"(?i)WhatsApp")
        self.assertRegex(block, r"(?i)Ligar")
        self.assertNotRegex(text, r"(?i)\b(call|chat with|free)\b")  # no English copy

    def test_c4_no_call_me_form_and_no_typed_number(self):
        block = _block()
        self.assertNotRegex(block, r"<(form|input|textarea|select)\b")
        self.assertNotRegex(block, r'type="tel"')
        self.assertNotRegex(block, r"(?i)me liga")

    def test_c5_block_uses_existing_tokens_and_hides_in_chat_state(self):
        self.assertRegex(HOME, r'(?s)<div class="hero-copy">(?:(?!</div>\s*<div class="feed").)*<nav class="try-ways"')
        self.assertRegex(HOME_CSS, r"\.stage\.is-chat \.hero-copy[,\s]")  # the block lives in the hero copy and hides with it
        rules = "".join(re.findall(r"\.(?:try-ways?|try-ico|try-txt|try-go|wa-block|wa-split|wa-half|wa-new|tel-way|qr-[\w-]+)[^{]*\{[^}]*\}", HOME_CSS))
        self.assertIn("--support-ink", rules)
        for token in re.findall(r"var\((--[\w-]+)", rules):
            self.assertIn(f"{token}:", HOME_CSS + (ASSETS / "styles.css").read_text(encoding="utf-8"), token)
        self.assertNotRegex(rules, r"#[0-9a-fA-F]{3,6}\b")  # DS tokens only, no new colours


class DeployInjection(unittest.TestCase):
    def test_step_declares_the_three_optional_vars(self):
        for var in META:
            self.assertTrue("vars." + var in DEPLOY, f"deploy.yml does not read vars.{var}")

    def test_set_vars_are_injected(self):
        code, out, html = _run_step({"PUBLIC_WHATSAPP_NUMBER": FAKE_WHATSAPP, "PUBLIC_PHONE_NUMBER": FAKE_PHONE, "PUBLIC_WHATSAPP_CALLS": "true"})
        self.assertEqual(code, 0, out)
        self.assertEqual(_meta(html, "lab019-whatsapp-number"), FAKE_WHATSAPP)
        self.assertEqual(_meta(html, "lab019-phone-number"), FAKE_PHONE)
        self.assertEqual(_meta(html, "lab019-whatsapp-calls"), "true")
        self.assertNotIn("__PUBLIC_", html)

    def test_unset_vars_become_empty_content(self):
        code, out, html = _run_step({})
        self.assertEqual(code, 0, out)  # optional: an unset var does not fail the deploy
        for name in META.values():
            self.assertEqual(_meta(html, name), "", name)
        self.assertNotRegex(html, r"__PUBLIC_(WHATSAPP_NUMBER|PHONE_NUMBER|WHATSAPP_CALLS)__")

    def test_calls_flag_accepts_only_empty_true_false(self):
        for value in ["", "true", "false"]:
            code, out, html = _run_step({"PUBLIC_WHATSAPP_CALLS": value})
            self.assertEqual(code, 0, f"{value!r}: {out}")
            self.assertEqual(_meta(html, "lab019-whatsapp-calls"), value)

    def test_invalid_value_fails_the_deploy(self):
        bad_numbers = ["5500000000000", "+" + "0500000000000", "+55 11 0000 0000", "+5511000", "+55110000000000000000", "abc", "+55110000000a", "+5511|00000000", "+5511&00000000"]
        bad = [(var, value) for var in ("PUBLIC_WHATSAPP_NUMBER", "PUBLIC_PHONE_NUMBER") for value in bad_numbers]
        bad += [("PUBLIC_WHATSAPP_CALLS", value) for value in ["TRUE", "1", "yes", "sim", "truee"]]
        for var, value in bad:
            code, out, _ = _run_step({var: value})
            self.assertNotEqual(code, 0, f"{var}={value!r} should fail the deploy")
            self.assertIn(var, out, f"{var}={value!r}: the message names the variable")


if __name__ == "__main__":
    unittest.main()
