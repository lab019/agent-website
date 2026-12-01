"""Acceptance (LIC-3844): a minimalist home that still sells. Short hero, the live composer, the channels to try, plans.

criterion -> test (max 2 per criterion)
c1 | hero: the title and a one-line subtitle (no "ao vivo" pill, no paragraph); three suggestions: price, a person, free trial | Minimalista::test_c1_short_hero_and_three_suggestions
c2 | under the composer, a strip to try the agent by WhatsApp message, WhatsApp call and phone call, hidden until a site number is configured, never with a number in the markup, gone in the conversation, one column on the phone | Minimalista::test_c2_channel_strip_under_the_composer + tests/sdk/site-lines.test.mjs c2
c3 | below the fold only what the agent does, the two plans (Plano Lab019 and Enterprise) and the closing call; use cases, security, how it works and the FAQ leave the page, with their structured data | Minimalista::test_c3_only_features_plans_and_closing_below_the_fold
c4 | "Conversar sobre Enterprise" and "Conversar com a Lab019" open the conversation on the site, never an e-mail | Minimalista::test_c4_sales_buttons_open_the_conversation
c5 | the footer says the agent works with 10 AI providers; no page links to a home section that left | Minimalista::test_c5_footer_providers_and_no_dead_home_anchors
c6 | the PTAX note points to the pricing page, which opens that answer from the hash | Minimalista::test_c6_ptax_note_points_to_the_pricing_page
c7 | the layout holds at 1440 and 390 px | prints in the LIC-3844 comment

Stdlib only.
"""
import re
import unittest
from pathlib import Path

SITE = Path(__file__).resolve().parent.parent / "site"
HOME = (SITE / "index.html").read_text(encoding="utf-8")
CSS = (SITE / "assets" / "home.css").read_text(encoding="utf-8")


def rule(selector: str) -> str:
    match = re.search(rf"(?m)^\s*{re.escape(selector)}\s*\{{([^}}]*)\}}", CSS)
    assert match, selector
    return match.group(1)


def mobile_rule(selector: str) -> str:
    match = re.search(rf"@media \(max-width: 640px\) \{{.*?\n  {re.escape(selector)} \{{([^}}]*)\}}", CSS, re.S)
    assert match, selector
    return match.group(1)


def text(html: str) -> str:
    words = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html)).strip()
    return re.sub(r" ([,.])", r"\1", words)


class Minimalista(unittest.TestCase):
    def test_c1_short_hero_and_three_suggestions(self):
        hero = re.search(r'<div class="hero-copy">(.*?)<div class="qr-pop"', HOME, re.S).group(1)
        self.assertEqual(text(re.search(r"<h1>.*?</h1>", hero, re.S).group(0)),
                         "Agentes de IA que atendem, cobram e executam. Com você no controle.")
        self.assertEqual(text(re.search(r'<p class="hero-sub">.*?</p>', hero, re.S).group(0)),
                         "Este é um deles, ao vivo. Pergunte qualquer coisa.")
        self.assertNotIn("live-pill", HOME)
        self.assertNotIn("try-ways", hero)  # the channels moved under the composer
        chips = re.search(r'<div class="chips start" id="chips">(.*?)</div>', HOME, re.S).group(1)
        self.assertEqual(re.findall(r"<button[^>]*>", chips), [
            '<button class="chip" type="button" data-ask="Quanto custa?">',
            '<button class="chip" type="button" data-team>',
            '<button class="chip" type="button" data-ask="Posso testar grátis?">',
        ])

    def test_c2_channel_strip_under_the_composer(self):
        row = re.search(r'<div class="try-row" hidden>.*?</nav>\s*</div>', HOME, re.S)
        self.assertTrue(row, "the strip ships hidden; site-lines.js shows it")
        row = row.group(0)
        self.assertLess(HOME.index('<div class="composer-zone">'), HOME.index('<div class="try-row"'))
        self.assertLess(HOME.index('<div class="try-row"'), HOME.index("</section>", HOME.index('<div class="composer-zone">')))
        self.assertIn("Prefere o WhatsApp ou o telefone? Sem cadastro.", text(row))
        self.assertRegex(row, r'<nav class="try-ways" hidden ')
        links = re.findall(r'<a class="try-way" data-site-line="([\w-]+)"( hidden)? href="#"[^>]*>(.*?)</a>', row, re.S)
        self.assertEqual([(kind, hidden) for kind, hidden, _ in links],
                         [("whatsapp", ""), ("whatsapp-call", " hidden"), ("call", "")])
        self.assertEqual([text(body) for _, _, body in links],
                         ["Mensagem no WhatsApp Texto ou áudio", "Ligar no WhatsApp Novo Chamada de voz pelo app", "Ligar pelo telefone"])
        self.assertIn('<small data-site-line="number"></small>', row)  # site-lines.js writes the number
        self.assertNotRegex(HOME, r"wa\.me/\d|tel:\+?\d")
        self.assertIn(".stage.is-chat .try-row", CSS)
        ways = rule(".try-ways")
        self.assertIn("grid-auto-flow:column", ways)  # 3 columns, or 2 when the line takes no WhatsApp calls
        self.assertNotIn("grid-template-columns", ways)
        self.assertIn("display:none", rule(".try-row[hidden], .try-ways[hidden], .try-way[hidden]"))
        self.assertIn("@media (max-width: 900px) { .try-txt b, .try-txt small { white-space:normal; } }", CSS)  # tablet: wrap, never cut
        self.assertIn("grid-auto-flow:row", mobile_rule(".try-ways"))
        self.assertIn("border-top:1px solid var(--border)", mobile_rule(".try-way + .try-way"))

    def test_c3_only_features_plans_and_closing_below_the_fold(self):
        main = HOME[HOME.index("</section>") + len("</section>"):HOME.index("</main>")]
        self.assertEqual(re.findall(r"<section[^>]*>", main), [
            '<section class="block" id="recursos">',
            '<section class="block soft" id="preco">',
            '<section class="block">',
        ])
        self.assertEqual(re.findall(r'<div class="price-card ([^"]+)">', main), ["main", "plan--enterprise"])
        for gone in ('id="casos"', 'id="seguranca"', 'id="governanca"', 'id="como-funciona"', 'id="faq"', "<details",
                     '"FAQPage"', '"VideoObject"', "function abre()"):
            self.assertNotIn(gone, HOME)

    def test_c4_sales_buttons_open_the_conversation(self):
        self.assertIn('<button class="btn btn-ghost" type="button" data-ask="Quero conhecer o plano Enterprise para a minha operação.">Conversar sobre Enterprise</button>', HOME)
        self.assertIn('<button class="btn btn-ghost" type="button" data-ask="Quero implantar a Lab019 na minha operação.">Conversar com a Lab019</button>', HOME)
        self.assertNotIn("mailto:contato@lab019.ai?subject", HOME)

    def test_c5_footer_providers_and_no_dead_home_anchors(self):
        footer = HOME[HOME.index('<footer class="footer">'):HOME.index("</footer>")]
        self.assertIn("Funciona com 10 provedores de IA, entre eles Sabiá-4, Claude, Gemini, GPT e DeepSeek, ou com a sua própria chave.",
                      text(re.search(r'<p class="models-line">.*?</p>', footer, re.S).group(0)))
        home_ids = set(re.findall(r'\bid="([^"]+)"', HOME))
        for page in SITE.rglob("*.html"):
            html = page.read_text(encoding="utf-8")
            prefix = "" if page == SITE / "index.html" else "/"
            for anchor in re.findall(rf'href="(?:https://lab019\.ai)?{prefix}#([\w-]+)"', html):
                self.assertIn(anchor, home_ids, f"{page.relative_to(SITE)} links to #{anchor}")

    def test_c6_ptax_note_points_to_the_pricing_page(self):
        self.assertIn('<a href="/preco/#ptax">Entenda a PTAX</a>', HOME)
        preco = (SITE / "preco" / "index.html").read_text(encoding="utf-8")
        self.assertIn('<details id="ptax">', preco)
        self.assertIn("location.hash", preco)


if __name__ == "__main__":
    unittest.main()
