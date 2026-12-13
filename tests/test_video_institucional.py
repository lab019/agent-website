"""Acceptance: o vídeo institucional (versão ilustrada, 78 s) entra na home e nas páginas de destino do Google.

criterion -> test
c1 | home, /whatsapp/, /voz/ e /cobranca-whatsapp/ mostram o vídeo logo depois do topo, nunca dentro dele (título, animação e botão de teste seguem na primeira tela) | Video::test_c1_video_logo_depois_do_topo
c2 | o vídeo é leve: sem autoplay, preload="none", poster, MP4 comprimido (< 10 MB) com o poster no repo | Video::test_c2_video_leve
c3 | o play passa pelo demo.js, que conta o primeiro play no GTM (video_play) | Video::test_c3_play_pelo_demo_js

Stdlib only.
"""
import re
import unittest
from pathlib import Path

SITE = Path(__file__).resolve().parent.parent / "site"
PAGES = {
    "index.html": ('<section class="stage"', '<section class="block" id="recursos">'),
    "whatsapp/index.html": ('<section class="page-hero hd-hero">', None),
    "voz/index.html": ('<section class="page-hero hd-hero">', None),
    "cobranca-whatsapp/index.html": ('<section class="page-hero hd-hero">', None),
}


def video_block(html: str) -> str:
    return re.search(r'<section class="[^"]*" id="video"[^>]*>.*?</section>', html, re.S).group(0)


class Video(unittest.TestCase):
    def test_c1_video_logo_depois_do_topo(self):
        for page, (hero, after) in PAGES.items():
            html = (SITE / page).read_text(encoding="utf-8")
            with self.subTest(page=page):
                hero_end = html.index("</section>", html.index(hero))
                video = html.index('id="video"')
                self.assertLess(hero_end, video)
                sections_between = re.findall(r"<section\b", html[hero_end:video])
                self.assertEqual(len(sections_between), 1, "o vídeo é a seção seguinte ao topo")
                if after:
                    self.assertLess(video, html.index(after))
                self.assertNotIn("institucional.mp4", html[:hero_end])

    def test_c2_video_leve(self):
        for page in PAGES:
            block = video_block((SITE / page).read_text(encoding="utf-8"))
            with self.subTest(page=page):
                tag = re.search(r"<video[^>]*>", block).group(0)
                self.assertIn('preload="none"', tag)
                self.assertIn("playsinline", tag)
                self.assertIn('poster="/assets/videos/institucional.jpg"', tag)
                self.assertNotIn("autoplay", tag)
                self.assertIn('<source src="/assets/videos/institucional.mp4" type="video/mp4" />', block)
        mp4 = SITE / "assets" / "videos" / "institucional.mp4"
        self.assertLess(mp4.stat().st_size, 10 * 1024 * 1024)
        self.assertTrue((SITE / "assets" / "videos" / "institucional.jpg").is_file())

    def test_c3_play_pelo_demo_js(self):
        for page in PAGES:
            html = (SITE / page).read_text(encoding="utf-8")
            with self.subTest(page=page):
                self.assertIn('<script src="/assets/demo.js" defer></script>', html)
                self.assertIn('<div class="demo', video_block(html))
                self.assertIn('data-video="institucional"', video_block(html))
                self.assertIn('class="demo-play"', video_block(html))
        js = (SITE / "assets" / "demo.js").read_text(encoding="utf-8")
        self.assertIn('event: "video_play"', js)
        self.assertIn("video_name: demo.dataset.video", js)
        css = (SITE / "assets" / "home.css").read_text(encoding="utf-8")
        self.assertIn(".demo:not(.demo-enhanced) .demo-play", css)


if __name__ == "__main__":
    unittest.main()
