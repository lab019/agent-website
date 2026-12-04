"""Aceite da imagem de prévia de link (og-image): sem preço, título e apoio da home, selos, fonte no repo, cache e preço antigo.

Somente stdlib. Rodar: python3 -m unittest discover -s tests
"""
import re
import struct
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import render_og_image  # noqa: E402

SITE = ROOT / "site"
OLD_PRICE = re.compile(r"R\$(?:\s|&nbsp;| )*(?:1?25)(?!\d)")


def og_refs():
    refs = []
    for page in sorted(SITE.rglob("*.html")):
        refs += [(page, v) for v in re.findall(r"og-image\.png\?v=(\w+)", page.read_text(encoding="utf-8"))]
    return refs


class OgImageTests(unittest.TestCase):
    def home_config(self):
        home = (SITE / "index.html").read_text(encoding="utf-8")
        return {"headline_html": render_og_image.headline_html(home), "support_line": render_og_image.support_line(home),
                "eyebrow": render_og_image.eyebrow_text(home)}

    def test_imagem_nao_tem_preco_e_fecha_com_teste_gratis(self):
        # O preço muda na fase de testes e as redes guardam a prévia em cache: a imagem não traz preço
        # nem token de preço, e fecha com "Teste grátis" e o endereço do site.
        template = render_og_image.TEMPLATE.read_text(encoding="utf-8")
        self.assertNotIn("plan_price", template)
        self.assertNotIn("plan_franchise", template)
        page = render_og_image.render_html(template, self.home_config())
        self.assertNotRegex(re.sub(r"<!--.*?-->", "", page, flags=re.DOTALL), r"R\$|/mês|crédito")
        self.assertIn("Teste grátis", page)
        self.assertIn("lab019.ai</span>", page)
        png = (SITE / "assets" / "og-image.png").read_bytes()
        self.assertEqual(struct.unpack(">II", png[16:24]), (1200, 630))

    def test_titulo_e_apoio_ficam_em_fluxo_para_o_titulo_longo_nao_cobrir_o_apoio(self):
        # O título da home ocupa três linhas na imagem; com top fixo ele cobria a linha de apoio.
        template = render_og_image.TEMPLATE.read_text(encoding="utf-8")
        body = template.split("<body>", 1)[1]
        self.assertRegex(body, r'<div class="copy">\s*<div class="eyebrow">.*</div>\s*<h1>.*</h1>\s*<div class="support">.*</div>\s*</div>')
        for selector in ("h1", ".support", ".eyebrow"):
            rule = re.search(r"^\s*%s \{([^}]*)\}" % re.escape(selector), template, re.MULTILINE).group(1)
            self.assertNotIn("position: absolute", rule, selector)

    def test_render_recusa_token_de_preco_que_sobrar_no_template(self):
        # Um token de preço que volte ao template não é preenchido por ninguém: o render falha em vez de publicar "{{".
        with self.assertRaises(render_og_image.RenderFailed):
            render_og_image.render_html("<b>{{plan_price|Assinatura}}</b>", self.home_config())

    def test_render_nao_depende_do_billing_e_falha_sem_chrome_sem_trocar_o_png(self):
        # O billing não entra mais na imagem: o script nem aceita um opener; sem Chrome falha e mantém o PNG.
        self.assertNotIn("opener", render_og_image.main.__code__.co_varnames)
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "assets").mkdir()
            target = Path(tmp) / "assets" / "og-image.png"
            target.write_bytes(b"antigo")
            (Path(tmp) / "index.html").write_text((SITE / "index.html").read_text(encoding="utf-8"), encoding="utf-8")
            self.assertEqual(render_og_image.main(["x", tmp], env={"CHROME_BIN": str(Path(tmp) / "sem-chrome")}), 1)
            self.assertEqual(target.read_bytes(), b"antigo")

    def test_fonte_da_imagem_fica_no_repo_e_o_deploy_redesenha(self):
        # Critério 2: HTML + script de render no repo; o deploy chama o script depois do preço das páginas.
        self.assertTrue(render_og_image.TEMPLATE.is_file())
        self.assertTrue((ROOT / "scripts" / "render_og_image.py").is_file())
        deploy = (ROOT / ".github" / "workflows" / "deploy.yml").read_text(encoding="utf-8")
        self.assertIn("python3 scripts/render_og_image.py site", deploy)
        self.assertLess(deploy.index("render_pricing.py site"), deploy.index("render_og_image.py site"))
        self.assertNotRegex(render_og_image.TEMPLATE.read_text(encoding="utf-8"), r"R\$\s*\d")

    def test_todas_as_paginas_apontam_a_versao_5_da_imagem(self):
        # Critérios 3 e 9: cache do WhatsApp/Facebook renovado em todas as páginas e no JSON-LD.
        refs = og_refs()
        self.assertGreaterEqual(len(refs), 30)
        self.assertEqual({v for _, v in refs}, {"5"})

    def test_titulo_e_apoio_da_imagem_vem_do_hero_da_home_e_o_build_falha_sem_h1(self):
        # Critérios 6 e 7: eyebrow, <h1> (com o destaque) e .hero-sub da home viram título e apoio; sem <h1> falha sem trocar o PNG.
        home = (SITE / "index.html").read_text(encoding="utf-8")
        self.assertEqual(render_og_image.headline_html(home), 'Agentes de IA que atendem, cobram e executam. <span class="accent">Com você no controle.</span>')
        self.assertEqual(render_og_image.eyebrow_text(home), "")  # the hero has no eyebrow: the line is hidden
        support = render_og_image.support_line(home)
        self.assertEqual(support, "Este é um deles, ao vivo. Pergunte qualquer coisa.")
        self.assertLessEqual(len(re.sub(r"<[^>]*>", "", support)), render_og_image.SUPPORT_MAX_CHARS)
        page = render_og_image.render_html(render_og_image.TEMPLATE.read_text(encoding="utf-8"), self.home_config())
        self.assertIn("Com você no controle.</span></h1>", page)
        self.assertNotIn("a preço de gente", page)
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "assets").mkdir()
            target = Path(tmp) / "assets" / "og-image.png"
            target.write_bytes(b"antigo")
            (Path(tmp) / "index.html").write_text("<html><body><p>sem titulo</p></body></html>", encoding="utf-8")
            self.assertEqual(render_og_image.main(["x", tmp], env={}), 1)
            self.assertEqual(target.read_bytes(), b"antigo")

    def test_imagem_so_tem_o_que_o_hero_da_home_tem(self):
        # Critério 8: sem selos de modelo na imagem (o hero da home não tem); só marca, chamada de teste grátis, eyebrow, título e apoio.
        template = render_og_image.TEMPLATE.read_text(encoding="utf-8")
        self.assertNotIn("pill", template)
        for name in ("Sabiá", "Claude", "Gemini", "GPT"):
            self.assertNotIn(name, template)
        hero = (SITE / "index.html").read_text(encoding="utf-8").split("<h1>")[0].split("hero-copy")[-1]
        self.assertNotRegex(hero, r"Sabiá|Claude|Gemini|GPT")

    def test_meta_de_compartilhamento_sem_preco_antigo(self):
        # Critério 4: og:*/twitter:*/description das páginas sem o R$25 (ou R$125 escrito) do preço antigo.
        metas = re.compile(r'<meta\s+(?:property|name)="(?:og|twitter):[^"]*"\s+content="([^"]*)"|<meta\s+name="description"\s+content="([^"]*)"')
        for page in sorted(SITE.rglob("*.html")):
            for groups in metas.findall(page.read_text(encoding="utf-8")):
                self.assertNotRegex("".join(groups), OLD_PRICE, str(page))


if __name__ == "__main__":
    unittest.main()
