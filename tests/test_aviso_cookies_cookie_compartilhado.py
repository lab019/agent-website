"""Acceptance LIC-3839: the website cookie notice stores the choice in the `lab019_consent` cookie of the whole
lab019.ai domain (same contract as the app's notice), uses the approved text, and the policy describes the notice
as the way to authorize Meta, in both languages.

criterion -> test
c1 | approved PT text and its EN equivalent in the notice | CookieNotice::test_c1_texts
c2 | accept/decline write the shared cookie with the right attributes (Domain only on lab019.ai hosts) | CookieNotice::test_c2_accept_and_decline_write_the_shared_cookie
c3 | only the current text version counts; copies that disagree or garbage count as unanswered (script run on a fake DOM) | CookieNotice::test_c3_version_and_fail_closed
c3 | the old localStorage choice is ignored | CookieNotice::test_c3b_old_localstorage_choice_is_ignored
c4 | policy: section 10 says one choice serves site and app, in PT and EN | CookieNotice::test_c4_policy_section_10
c5 | policy: Meta is authorized by the cookie notice, withdrawn also by clearing cookies | CookieNotice::test_c5_policy_meta_section

Stdlib only.
"""
import json
import re
import shutil
import subprocess
import unittest
from pathlib import Path

SITE = Path(__file__).resolve().parent.parent / "site"
JS = (SITE / "assets" / "analytics.js").read_text(encoding="utf-8")


_HARNESS = r"""
const opts = JSON.parse(process.argv[1]);
const src = require('fs').readFileSync(0, 'utf8').split('__GTM_CONTAINER_ID__').join('GTM-TEST123')
  .split('var REQUIRE_CONSENT = false').join('var REQUIRE_CONSENT = ' + (opts.require ? 'true' : 'false'));
const written = [];
let banner = false, gtm = false;
const handlers = {};
const stub = (name) => ({ addEventListener: (_, f) => { handlers[name] = f; } });
const el = {
  className: '', id: '', parentNode: { removeChild() {} }, offsetHeight: 0,
  setAttribute() {}, set innerHTML(v) {},
  querySelector: (sel) => stub(sel.indexOf('accept') >= 0 ? 'accept' : 'deny'),
};
const doc = {
  readyState: 'complete',
  documentElement: { lang: 'pt-BR', classList: { add() {}, remove() {} }, style: { setProperty() {}, removeProperty() {} } },
  head: { appendChild: () => { gtm = true; } },
  body: { appendChild: () => { banner = true; } },
  getElementById: () => null,
  createElement: () => el,
  addEventListener() {},
  get cookie() { return opts.cookie; },
  set cookie(v) { written.push(v); opts.cookie = v.split(';')[0]; },
};
global.window = { location: { hostname: opts.host }, addEventListener() {}, removeEventListener() {} };
global.document = doc;
global.navigator = {};
global.localStorage = { getItem: () => opts.old, setItem() { throw new Error('localStorage must not be used'); } };
new Function(src).call(global);
if (opts.click) handlers[opts.click]();
console.log(JSON.stringify({ banner, gtm, written }));
"""


def _run_notice(cookie, click=None, host="lab019.ai", old_local_storage=None, require_consent=True):
    # Defaults to the consent-required mode (the notice's contract); the campaign test phase runs without it.
    opts = {"cookie": cookie, "click": click, "host": host, "old": old_local_storage, "require": require_consent}
    out = subprocess.run(
        ["node", "-e", _HARNESS, json.dumps(opts)],
        input=JS,
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    return json.loads(out)


def _text(page: str) -> str:
    html = (SITE / page / "index.html").read_text(encoding="utf-8")
    html = re.sub(r"<[^>]+>", " ", html)
    return re.sub(r"\s+", " ", html)


@unittest.skipUnless(shutil.which("node"), "node is needed to run the notice script")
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

    def test_c3_version_and_fail_closed(self):
        # Behavior: run analytics.js against a fake DOM and see what the visitor gets.
        cases = {
            "no cookie": ("", True, False),
            "granted, current version": ("lab019_consent=granted%7C2026-11-29", False, True),
            "denied, current version": ("lab019_consent=denied%7C2026-11-29", False, False),
            "granted, old text version": ("lab019_consent=granted%7C2026-11-28", True, False),
            "granted, no version": ("lab019_consent=granted", True, False),
            "garbage value": ("lab019_consent=maybe%7C2026-11-29", True, False),
            "two copies that disagree": (
                "lab019_consent=granted%7C2026-11-29; lab019_consent=denied%7C2026-11-29",
                True,
                False,
            ),
        }
        for name, (cookie, banner, gtm) in cases.items():
            with self.subTest(name):
                r = _run_notice(cookie)
                self.assertEqual(r["banner"], banner, r)
                self.assertEqual(r["gtm"], gtm, r)

    def test_test_phase_loads_gtm_for_everyone_without_notice(self):
        # Campaign test phase (dez/2026): REQUIRE_CONSENT = false in the shipped file.
        self.assertIn("var REQUIRE_CONSENT = false", JS)
        for cookie in ("", "lab019_consent=denied%7C2026-11-29", "lab019_consent=granted%7C2026-11-29"):
            with self.subTest(cookie=cookie):
                r = _run_notice(cookie, require_consent=False)
                self.assertTrue(r["gtm"], r)
                self.assertFalse(r["banner"], r)
                # Does not answer the app's notice on the visitor's behalf.
                self.assertEqual(r["written"], [], r)

    def test_c2_accept_and_decline_write_the_shared_cookie(self):
        acc = _run_notice("", click="accept", host="lab019.ai")
        self.assertIn("lab019_consent=granted%7C2026-11-29", acc["written"][-1])
        for attr in ("Path=/", "Max-Age=15552000", "SameSite=Lax", "Secure", "Domain=.lab019.ai"):
            self.assertIn(attr, acc["written"][-1])
        self.assertTrue(acc["gtm"])
        dec = _run_notice("", click="deny", host="www.lab019.ai")
        self.assertIn("lab019_consent=denied%7C2026-11-29", dec["written"][-1])
        self.assertIn("Domain=.lab019.ai", dec["written"][-1])
        self.assertFalse(dec["gtm"])
        local = _run_notice("", click="accept", host="localhost")
        self.assertNotIn("Domain=", local["written"][-1])

    def test_c3b_old_localstorage_choice_is_ignored(self):
        r = _run_notice("", old_local_storage="granted")
        self.assertTrue(r["banner"])
        self.assertFalse(r["gtm"])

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
