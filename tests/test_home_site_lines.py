"""Acceptance (LIC-3874, decision 425): the site's WhatsApp and phone buttons use the Lab019 commercial account's
numbers, injected by the deploy from repo Variables; no number in the code, no fetch, and an unconfigured button
does not show.

criterion -> test
CA2 | the deploy injects the three optional vars (empty when unset); an invalid number or calls flag fails it naming the variable | DeployInjection::test_deploy_step_injects_or_fails
CA2 | no number in the code | tests/test_home_minimalista.py::test_c2
CA2 | visibility per button | tests/sdk/site-lines.test.mjs

Fake numbers only (+5500000000000, +551100000000, +15550000000).  Stdlib only; the deploy step's shell is run on a temp copy of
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
HOME_CSS = (ASSETS / "home.css").read_text(encoding="utf-8")
DEPLOY = (ROOT / ".github" / "workflows" / "deploy.yml").read_text(encoding="utf-8")
STEP_NAME = "Inject public chat config"
FAKE_WHATSAPP = "+5500000000000"
FAKE_PHONE = "+551100000000"
FAKE_FOREIGN = "+15550000000"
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

    def test_c5_block_uses_existing_tokens_and_sits_under_the_conversation(self):
        # the strip sits in the stage, right under the embedded conversation (decision 433: the site keeps its own fixed numbers)
        self.assertLess(HOME.index('id="conversa-lab019"'), HOME.index('<div class="try-row"'))
        self.assertLess(HOME.index('<div class="try-row"'), HOME.index("</section>", HOME.index('id="conversa-lab019"')))
        rules = "".join(re.findall(r"\.(?:try-ways?|try-ico|try-txt|try-go|wa-block|wa-split|wa-half|wa-new|tel-way|qr-[\w-]+)[^{]*\{[^}]*\}", HOME_CSS))
        self.assertIn("--support-ink", rules)
        for token in re.findall(r"var\((--[\w-]+)", rules):
            self.assertIn(f"{token}:", HOME_CSS + (ASSETS / "styles.css").read_text(encoding="utf-8"), token)
        self.assertNotRegex(rules, r"#[0-9a-fA-F]{3,6}\b")  # DS tokens only, no new colours


class DeployInjection(unittest.TestCase):
    def test_deploy_step_injects_or_fails(self):
        W, P, C = "PUBLIC_WHATSAPP_NUMBER", "PUBLIC_PHONE_NUMBER", "PUBLIC_WHATSAPP_CALLS"
        ok = [  # env -> expected meta contents (whatsapp, phone, calls)
            ({W: FAKE_WHATSAPP, P: FAKE_PHONE, C: "true"}, (FAKE_WHATSAPP, FAKE_PHONE, "true")),
            ({W: FAKE_FOREIGN, P: FAKE_FOREIGN, C: "false"}, (FAKE_FOREIGN, FAKE_FOREIGN, "false")),
            ({}, ("", "", "")),
        ]
        for env, expected in ok:
            code, out, html = _run_step(env)
            self.assertEqual(code, 0, out)
            self.assertEqual(tuple(_meta(html, name) for name in META.values()), expected, env)
            self.assertNotIn("__PUBLIC_", html)
        bad = [(W, "5500000000000"), (P, "+55 11 0000 0000"), (W, "+5511000"), (P, "+5511|00000000"), (C, "TRUE"), (C, "yes")]
        for var, value in bad:
            code, out, _ = _run_step({var: value})
            self.assertNotEqual(code, 0, f"{var}={value!r} should fail the deploy")
            self.assertIn(var, out, f"{var}={value!r}: the message names the variable")


if __name__ == "__main__":
    unittest.main()
