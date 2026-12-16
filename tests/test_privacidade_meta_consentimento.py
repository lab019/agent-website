"""Acceptance LIC-3724 (criterion 1): the privacy policy names Meta, the data, the purpose, the legal basis and
how to withdraw consent, with the new date, in both languages.

criterion -> test
c1 | PT policy: Meta, data (no e-mail/phone/name), purpose, legal basis, withdrawal, IP/UA retention, new date | PrivacyMeta::test_c1_pt_policy_covers_meta
c1 | EN policy says the same, with the same version | PrivacyMeta::test_c1_en_policy_covers_meta

Stdlib only.
"""
import re
import unittest
from pathlib import Path

SITE = Path(__file__).resolve().parent.parent / "site"
# Current policy version (bumped on 2026-12-16 for the DeepSeek and Voyage AI operators; before: 2026-12-09, MCP connector section, LIC-3932; the cookie notice text version
# is separate: CONSENT_TEXT_VERSION in assets/analytics.js).
VERSION = "2026-12-16"


def _text(page: str) -> str:
    html = (SITE / page / "index.html").read_text(encoding="utf-8")
    html = re.sub(r"<[^>]+>", " ", html)
    return re.sub(r"\s+", " ", html)


class PrivacyMeta(unittest.TestCase):
    def test_c1_pt_policy_covers_meta(self):
        t = _text("privacidade")
        self.assertIn(f"Versão: {VERSION}", t)
        self.assertIn("16 de dezembro de 2026", t)
        for needle in (
            "Meta Platforms",
            "identificador do clique no anúncio",
            "endereço IP",
            "medir e otimizar",
            "consentimento (art. 7º, I",
            "Como retirar o consentimento",
            "Configurações",
            "aceitou o aviso de cookies",
            "não vem aceito de antemão",
            "limpando os cookies do navegador",
            "origem do evento",
            "Por quanto tempo guardamos o IP e o navegador",
            "apagados quando a conta é encerrada",
            "Não enviamos seu e-mail, seu telefone nem seu nome",
        ):
            self.assertIn(needle, t, needle)

    def test_c1_en_policy_covers_meta(self):
        t = _text("en/privacy")
        self.assertIn(f"Version: {VERSION}", t)
        self.assertIn("December 16, 2026", t)
        for needle in (
            "Meta Platforms",
            "ad click identifier",
            "IP address",
            "measure and optimize",
            "consent (art. 7, I",
            "How to withdraw consent",
            "Settings",
            "accepted the cookie notice",
            "not accepted in advance",
            "clearing your browser's cookies",
            "its origin (the website)",
            "How long we keep the IP address and browser",
            "erased when the account is closed",
            "We do not send your email, phone number or name",
        ):
            self.assertIn(needle, t, needle)


if __name__ == "__main__":
    unittest.main()
