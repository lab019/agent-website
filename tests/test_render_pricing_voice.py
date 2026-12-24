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
PAGE = "<p>Telephony.{{voice_price_note|}}</p><p>{{plan_price|FB}}</p>"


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


class VoicePriceNote(unittest.TestCase):
    def test_the_page_shows_the_telephony_price_of_each_call_type_from_the_billing_quote(self):
        code, page, urls, _ = build(QUOTE)
        self.assertEqual(code, 0)
        self.assertIn("a telefonia sai a R$ 0,10 numa ligação recebida, R$ 0,30 para telefone fixo e R$ 0,70 para celular por minuto", page)
        self.assertTrue(any(u.endswith("/billing/v1/pricing/voice-minute") for u in urls))
        self.assertNotIn("{{", page)

    def test_a_price_the_billing_could_not_make_is_never_published_as_free(self):
        for quote in (
            {**QUOTE, "telephony": {"inbound": None, "fixed": None, "mobile": None}},
            {**QUOTE, "telephony": {"inbound": {"usd": "0", "brl": "0"}}},
            {**QUOTE, "price_version": "v3.1"},
            "not-a-quote",
        ):
            code, page, _, err = build(quote)
            self.assertEqual(code, 0)
            self.assertTrue(page.startswith("<p>Telephony.</p>"), page)
            self.assertIn("voice price not rendered", err)
        _, page, _, _ = build({**QUOTE, "telephony": {"mobile": {"usd": "0.1400", "brl": None}, "fixed": None}})
        self.assertIn("a telefonia sai a US$ 0,14 para celular por minuto", page)

    def test_a_billing_that_does_not_answer_keeps_the_page_text_and_the_build_passes(self):
        code, page, _, err = build(urllib.error.HTTPError("u", 429, "rate_limited", {}, None))
        self.assertEqual(code, 0)
        self.assertTrue(page.startswith("<p>Telephony.</p>"), page)
        self.assertIn("voice price not rendered", err)


if __name__ == "__main__":
    unittest.main()
