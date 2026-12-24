"""The /preco page shows the monthly price of a local number in Brazil, read at build time from the billing's public
quote (no org); a missing or unusable quote keeps the page text it has and never breaks the build."""
import contextlib
import io
import json
import sys
import tempfile
import unittest
import urllib.error
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import render_pricing  # noqa: E402

PLAN = {"plan_id": "base", "price_brl_cents": 13700, "currency": "BRL", "trial_credits": 5000000, "fx_brl_per_usd": "4.0"}
QUOTE = {
    "country": "BR",
    "number_type": "local",
    "monthly_price_usd": "8.50",
    "monthly_price_brl": "42.50",
    "billing_model": "wallet",
    "quote_basis": "debited_from_balance",
    "unavailable_reason": None,
}
PAGE = "<p>Catalog text.{{number_price_note|}}</p><p>{{plan_price|FB}}</p>"


class Opener:
    """HTTP edge double: the plan answers the plan route, `number` answers the number quote route."""

    def __init__(self, number):
        self.number, self.urls = number, []

    def __call__(self, request, timeout=None):
        url = getattr(request, "full_url", request)
        self.urls.append(url)
        if "pricing/number" in url:
            if isinstance(self.number, Exception):
                raise self.number
            body = json.dumps(self.number)
        elif url.endswith("/public/plans"):
            raise urllib.error.HTTPError(url, 404, "no plans", {}, None)
        else:
            body = json.dumps(PLAN)

        class Response:
            status = 200

            def read(self, *a):
                return body.encode()

            def getcode(self):
                return 200

            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

        return Response()


def build(number):
    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp) / "preco.html").write_text(PAGE, encoding="utf-8")
        opener = Opener(number)
        err = io.StringIO()
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err):
            code = render_pricing.main(["render_pricing.py", tmp], env={}, opener=opener)
        return code, (Path(tmp) / "preco.html").read_text(encoding="utf-8"), opener.urls, err.getvalue()


class NumberPriceNote(unittest.TestCase):
    def test_the_page_shows_the_number_price_from_the_billing_quote_in_reais_and_dollars(self):
        code, page, urls, _ = build(QUOTE)
        self.assertEqual(code, 0)
        self.assertIn("a partir de R$ 42,50 por mês (US$ 8,50), debitado do saldo", page)
        self.assertTrue(any(u.endswith("/billing/v1/pricing/number?country=BR&number_type=local") for u in urls))
        _, usd_only, _, _ = build(dict(QUOTE, monthly_price_brl=None))
        self.assertIn("a partir de US$ 8,50 por mês, debitado do saldo", usd_only)
        self.assertNotIn("R$ 42", usd_only)

    def test_without_a_usable_quote_the_page_keeps_its_text_and_the_build_succeeds(self):
        for number in (
            dict(QUOTE, monthly_price_usd=None, unavailable_reason="number_cost_unknown"),
            dict(QUOTE, monthly_price_usd="0"),
            dict(QUOTE, billing_model="stripe"),
            urllib.error.HTTPError("u", 429, "rate_limited", {}, None),
            OSError("down"),
        ):
            code, page, _, err = build(number)
            self.assertEqual(code, 0, number)
            self.assertEqual(page, '<p>Catalog text.</p><p><span data-plan="price">R$ 137</span></p>', number)
            self.assertIn("number price not rendered", err)


if __name__ == "__main__":
    unittest.main()
