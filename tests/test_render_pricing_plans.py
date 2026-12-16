"""Acceptance (LIC-4059): /preco lists every plan on sale, in the storefront order, with the recommended one marked.

critério -> teste
c1 | the page shows one card per plan on sale, in order, with tagline, price, recommended | test_cards_follow_the_storefront_order_and_mark_the_recommended
c1 | texts coming from the billing are escaped and a plan without what the card needs is refused | test_billing_texts_are_escaped_and_an_unusable_plan_is_refused
c3 | meta and JSON-LD follow the lowest fee on sale (offers.price, "a partir de") | test_cards_follow_the_storefront_order_and_mark_the_recommended
c2 | /plans missing or unusable: the build still succeeds and keeps the single-plan card          | test_a_missing_plans_route_keeps_the_single_plan_card

No network: a fake opener answers at the HTTP edge. Stdlib only.
"""
import contextlib
import io
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
import urllib.error
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import render_pricing  # noqa: E402

PLAN = {"plan_id": "plus", "price_brl_cents": 19900, "currency": "BRL", "franchise_credits": 50_000_000,
        "trial_credits": 5_000_000, "fx_brl_per_usd": "4.000000"}
PLANS = {
    "plans": [
        {"plan_id": "basic", "name": "Básico", "tagline": "Para começar a atender pelo chat", "recommended": False,
         "position": 1, "price_brl_cents": 9900, "currency": "BRL", "franchise_credits": 25_000_000,
         "profile": {"channels": ["chat"], "phone_number": False, "broadcasts": False, "models_count": 2,
                     "cycle_spend_cap_credits": None}},
        {"plan_id": "plus", "name": "Plus", "tagline": None, "recommended": True, "position": 2,
         "price_brl_cents": 19900, "currency": "BRL", "franchise_credits": 50_000_000,
         "profile": {"channels": ["chat", "whatsapp", "voice"], "phone_number": True, "broadcasts": True,
                     "models_count": 12, "cycle_spend_cap_credits": 100_000_000}},
    ],
    "trial_credits": 5_000_000,
    "fx_brl_per_usd": "4.000000",
}
PAGE = (
    '<section><div class="pricing-wrap pricing-wrap--plans"><!--plans:begin--><article class="plan">OLD</article>'
    '<!--plans:end--><article id="enterprise">ENT</article></div><p>a partir de {{plan_price_from|FB}}</p></section>'
    '<div class="prices--plans"><!--plans:begin:home--><div class="price-card">OLDHOME</div><!--plans:end--></div>'
    '<meta name="description" content="Planos a partir de {{plan_price_from|FB}} por mês" />'
    '<script type="application/ld+json">{"offers": {"price": "{{plan_price_number|FB}}"}}</script>'
)


class Opener:
    def __init__(self, plans):
        self.plans, self.urls = plans, []

    def __call__(self, request, timeout=None):
        url = request.full_url
        self.urls.append(url)
        if url.endswith("/billing/v1/public/plan"):
            return _Response(json.dumps(PLAN))
        if isinstance(self.plans, Exception):
            raise self.plans
        return _Response(json.dumps(self.plans))


class _Response:
    def __init__(self, body):
        self.status, self._body = 200, body.encode("utf-8")

    def read(self, *_):
        return self._body

    def getcode(self):
        return self.status

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False


def build(plans):
    with tempfile.TemporaryDirectory() as tmp:
        site = Path(tmp)
        (site / "preco.html").write_text(PAGE, encoding="utf-8")
        err = io.StringIO()
        with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
            code = render_pricing.main(["render_pricing.py", str(site)], env={}, opener=Opener(plans))
        return code, (site / "preco.html").read_text(encoding="utf-8"), err.getvalue()


class PlansOnSale(unittest.TestCase):
    def test_cards_follow_the_storefront_order_and_mark_the_recommended(self):
        code, out, _ = build(PLANS)

        self.assertEqual(code, 0)
        self.assertNotIn("OLD", out)
        self.assertNotIn("OLDHOME", out)  # the home block is drawn too, in the home's markup
        self.assertEqual(out.count('class="price-card main"'), 1)
        self.assertLess(out.index("Básico"), out.index("Plus"))
        self.assertLess(out.index("Plus"), out.index('id="enterprise"'))
        self.assertIn("Para começar a atender pelo chat", out)
        self.assertEqual(out.count("Recomendado"), 2)  # once on /preco's grid and once on the home's
        self.assertIn("R$ 99", out)
        self.assertIn("R$ 199", out)
        self.assertIn("a partir de R$ 99", out)  # the lowest fee of the plans on sale
        self.assertIn('content="Planos a partir de R$ 99 por mês"', out)  # meta follows the lowest fee
        self.assertIn('"price": "99.00"', out)  # JSON-LD offers.price is that same lowest fee
        self.assertIn("Sem disparos", out)  # what a plan does not include is said, not hidden
        self.assertIn("12 modelos de IA", out)
        self.assertIn("Teto de gasto por ciclo de R$ 400*", out)  # 100 USD x 4

    def test_billing_texts_are_escaped_and_an_unusable_plan_is_refused(self):
        evil = json.loads(json.dumps(PLANS))
        evil["plans"][0]["name"] = '<img src=x onerror="alert(1)">'
        _, out, _ = build(evil)
        self.assertNotIn("<img", out)

        bare = json.loads(json.dumps(PLANS))
        bare["plans"][0]["profile"] = None  # a plan without profile has no summary list
        bare["plans"][1]["profile"]["channels"] = ["chat", "carrier-pigeon"]  # unknown ids are ignored
        code, out, _ = build(bare)
        self.assertEqual(code, 0)
        self.assertNotIn("Sem disparos", out)
        self.assertNotIn("carrier-pigeon", out)

        for broken in (
            {"plans": [], "fx_brl_per_usd": "4"},
            dict(PLANS, plans=[dict(PLANS["plans"][0], price_brl_cents=0)]),
            dict(PLANS, plans=[dict(p, recommended=True) for p in PLANS["plans"]]),
            dict(PLANS, plans=[dict(PLANS["plans"][0], tagline="x" * 81)]),
        ):
            with self.assertRaises(render_pricing.PlanUnavailable):
                render_pricing.build_plans(broken)

    def test_a_missing_plans_route_keeps_the_single_plan_card(self):
        missing = urllib.error.HTTPError("https://api.example.test", 404, "no_plan_on_sale", {}, None)
        code, out, err = build(missing)

        self.assertEqual(code, 0)
        self.assertIn("OLD", out)  # the card in the source stays
        self.assertIn("OLDHOME", out)
        self.assertIn("a partir de R$ 199", out)  # the fee of the plan the billing already gave
        self.assertIn('"price": "199.00"', out)  # and so does the JSON-LD
        self.assertIn("warning: plans not rendered", err)


class BrowserParity(unittest.TestCase):
    """LIC-4059: assets/live-pricing.js redraws the plans in the browser; it must write the same cards as the build."""

    def _browser(self, payload, variant="preco"):
        script = (
            "const live = require(process.argv[1]);"
            "const out = live.plansHtml(JSON.parse(process.argv[2]), 'https://app.lab019.ai', process.argv[3]);"
            "process.stdout.write(JSON.stringify(out));"
        )
        done = subprocess.run(
            ["node", "-e", script, str(ROOT / "site" / "assets" / "live-pricing.js"), json.dumps(payload), variant],
            capture_output=True, text=True, check=True,
        )
        return json.loads(done.stdout)

    @unittest.skipIf(shutil.which("node") is None, "node is not installed")
    def test_the_browser_writes_the_same_grid_as_the_build_for_the_same_answer(self):
        evil = json.loads(json.dumps(PLANS))
        evil["plans"][0]["name"] = ' <b>"Básico" & \'Co\'</b> '
        evil["plans"][0]["tagline"] = "Chat & \"voz\""
        bare = json.loads(json.dumps(PLANS))
        bare["plans"][0]["profile"] = None
        bare["plans"][1]["profile"]["channels"] = ["chat", "carrier-pigeon", "voice"]
        unordered = json.loads(json.dumps(PLANS))
        unordered["plans"].reverse()
        no_franchise = json.loads(json.dumps(PLANS))
        no_franchise["plans"][0]["franchise_credits"] = None
        for payload in (PLANS, evil, bare, unordered, no_franchise):
            built = render_pricing.build_plans(payload)
            self.assertEqual(self._browser(payload), built["cards"])
            self.assertEqual(self._browser(payload, "home"), built["cards_home"])  # the home's markup too


if __name__ == "__main__":
    unittest.main()
