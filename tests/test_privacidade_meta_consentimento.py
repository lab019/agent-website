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
# Current policy version (bumped on 2026-12-23 for the TypeSafe AI (Jev) model-choice use, LIC-4097; before: 2026-12-22, TypeSafe AI (Jev) operator; 2026-12-16, DeepSeek and Voyage AI operators; before that: 2026-12-09, MCP connector section, LIC-3932; the cookie notice text version
# is separate: CONSENT_TEXT_VERSION in assets/analytics.js).
VERSION = "2026-12-23"


def _text(page: str) -> str:
    html = (SITE / page / "index.html").read_text(encoding="utf-8")
    html = re.sub(r"<[^>]+>", " ", html)
    return re.sub(r"\s+", " ", html)


class PrivacyMeta(unittest.TestCase):
    def test_c1_pt_policy_covers_meta(self):
        t = _text("privacidade")
        self.assertIn(f"Versão: {VERSION}", t)
        self.assertIn("23 de dezembro de 2026", t)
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
        self.assertIn("December 23, 2026", t)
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


class PrivacyTypeSafeJev(unittest.TestCase):
    """LIC-4097 (decision 585): TypeSafe AI (Jev) is listed as an operator, with what it receives, in both languages.
    Facts from the code: the model-choice excerpt is masked (placeholders) and the endpoint is in the United States; no training/retention claim (the docs do not say)."""

    def test_pt_lists_typesafe_jev_with_the_data_it_receives(self):
        t = _text("privacidade")
        for needle in (
            "TypeSafe AI (Jev)",
            "sem gerar texto",
            "o assunto mudou",
            "até 2.000 caracteres",
            "até 1.500",
            "últimas 30 mensagens (até 20.000 caracteres)",
            "e-mail, CPF e telefone são trocados por marcadores",
            "qual modelo de IA responde cada mensagem recebida",
            "com e-mail, CPF e telefone trocados por marcadores antes do envio",
            "todos os canais de texto, menos voz",
            "fica nos Estados Unidos",
        ):
            self.assertIn(needle, t, needle)

    def test_en_lists_typesafe_jev_with_the_data_it_receives(self):
        t = _text("en/privacy")
        for needle in (
            "TypeSafe AI (Jev)",
            "without generating text",
            "the subject changed",
            "up to 2,000 characters",
            "up to 1,500",
            "last 30 messages (up to 20,000 characters)",
            "email, tax ID (CPF) and phone numbers are replaced by placeholders",
            "which AI model answers each incoming message",
            "with email, tax ID (CPF) and phone numbers replaced by placeholders before sending",
            "all text channels, except voice",
            "is in the United States",
        ):
            self.assertIn(needle, t, needle)


if __name__ == "__main__":
    unittest.main()
