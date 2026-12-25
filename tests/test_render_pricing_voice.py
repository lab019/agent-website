"""The /preco page shows the telephony price per started minute, read at build time from the billing's public voice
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
    "price_version": "v4",
    "unit": "started_minute",
    "voice": {"usd": "0.0707", "brl": "0.35"},
    "telephony": {
        "inbound": {"usd": "0.0200", "brl": "0.10"},
        "fixed": {"usd": "0.0600", "brl": "0.30"},
        "mobile": {"usd": "0.1400", "brl": "0.70"},
    },
    "fx_brl_per_usd": "5.000000",
    "unavailable_reason": None,
}
PAGE = "<p>Voice {{voice_price|R$ 0,40}}.{{voice_price_note|}}</p><p>{{plan_price|FB}}</p>"


class Opener:
    """HTTP edge double: `voice` answers the voice quote route, the plan route answers the plan."""

    def __init__(self, voice):
        self.voice, self.urls = voice, []

    def __call__(self, request, timeout=None):
        url = getattr(request, "full_url", request)
        self.urls.append(url)
        if "pricing/voice-minute" in url:
            if isinstance(self.voice, Exception):
                raise self.voice
            body = json.dumps(self.voice)
        elif url.endswith("/public/plans") or "pricing/number" in url:
            raise urllib.error.HTTPError(url, 404, "no route", {}, None)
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


def build(voice):
    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp) / "preco.html").write_text(PAGE, encoding="utf-8")
        opener = Opener(voice)
        err = io.StringIO()
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err):
            code = render_pricing.main(["render_pricing.py", tmp], env={}, opener=opener)
        return code, (Path(tmp) / "preco.html").read_text(encoding="utf-8"), opener.urls, err.getvalue()


REFERENCE = "<p>Voice R$ 0,40.</p>"  # what the page keeps when the quote is not usable


class VoicePrices(unittest.TestCase):
    def test_the_page_shows_the_voice_and_the_telephony_prices_from_the_billing_quote_with_the_ptax_mark(self):
        code, page, urls, _ = build(QUOTE)
        self.assertEqual(code, 0)
        self.assertIn("Voice R$ 0,35*.", page)
        self.assertIn(
            "Pela PTAX mais recente, a telefonia por minuto sai a R$ 0,10* numa ligação recebida, "
            "R$ 0,30* para telefone fixo e R$ 0,70* para celular.",
            page,
        )
        self.assertTrue(any(u.endswith("/billing/v1/pricing/voice-minute") for u in urls))
        self.assertNotIn("{{", page)

    def test_a_quote_the_billing_could_not_make_keeps_the_reference_price_and_the_build_passes(self):
        unusable = (
            {**QUOTE, "voice": None, "telephony": {"inbound": None, "fixed": None, "mobile": None}},
            {**QUOTE, "voice": {"usd": "0", "brl": "0"}, "telephony": {"inbound": {"usd": "0", "brl": "0"}}},
            {**QUOTE, "price_version": "v3.1"},
            "not-a-quote",
            urllib.error.HTTPError("u", 429, "rate_limited", {}, None),
        )
        for quote in unusable:
            code, page, _, err = build(quote)
            self.assertEqual(code, 0)
            self.assertTrue(page.startswith(REFERENCE), page)  # "a free minute" is never printed
            self.assertIn("voice price not rendered", err)
        # no reais amount (no fresh rate): dollars for the telephony, the reference price for the voice
        _, page, _, _ = build({**QUOTE, "voice": {"usd": "0.0707", "brl": None},
                               "telephony": {"mobile": {"usd": "0.1400", "brl": None}, "fixed": None}})
        self.assertTrue(page.startswith("<p>Voice R$ 0,40. Pela PTAX mais recente, a telefonia por minuto sai a US$ 0,14 para celular.</p>"), page)


if __name__ == "__main__":
    unittest.main()
