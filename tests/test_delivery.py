import io
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import Mock, patch

import pymupdf
from PIL import Image

from arxiv_kobo.__main__ import main
from arxiv_kobo.instapaper import ADD_URL

BASE = "https://library.example/kobo/"
ARTICLE = BASE + "articles/2607-12246v1/"
SOURCE = "https://arxiv.org/abs/2607.12246v1"
HTML = """
<p class="arxiv-id">arXiv:2607.12246v1 1 Jul 2026</p>
<article class="ltx_document">
  <h1 class="ltx_title_document">Test paper</h1>
  <div class="ltx_authors"><span class="ltx_personname">A. Author</span></div>
  <p>Paper body.</p>
  <img src="2607.12246v1/figure.png" alt="Example">
</article>
"""


class DeliveryTests(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(tempfile.TemporaryDirectory())
        self.root = Path(directory)
        self.page = self.root / "articles" / "2607-12246v1" / "index.html"
        self.options = [
            "--site-dir", directory, "--public-base-url", BASE, "--wait", "0"
        ]
        self.enterContext(patch.dict("os.environ", {"INSTAPAPER_USERNAME": "reader"}))
        self.output = self.enterContext(redirect_stdout(io.StringIO()))
        self.errors = self.enterContext(redirect_stderr(io.StringIO()))
        png = io.BytesIO()
        Image.new("RGBA", (6, 8), (0, 0, 0, 0)).save(png, format="PNG")
        with pymupdf.open() as document:
            document.new_page()
            pdf = document.tobytes()
        self.fetch = self.enterContext(patch("arxiv_kobo.arxiv.fetch_response"))
        self.fetch.side_effect = [
            Mock(text=HTML), Mock(content=pdf), Mock(content=png.getvalue())
        ]
        session_factory = self.enterContext(patch("arxiv_kobo.instapaper.requests.Session"))
        self.session = session_factory.return_value.__enter__.return_value
        self.session.post.return_value.status_code = 201

    def test_send_builds_verifies_and_saves(self):
        def public_get(url, **kwargs):
            path = self.page if url == ARTICLE else self.page.parent / url.rsplit("/", 1)[-1]
            return Mock(content=path.read_bytes())

        self.session.get.side_effect = public_get
        self.assertEqual(main([*self.options, "send", SOURCE]), 0, self.errors.getvalue())
        self.assertIn(ARTICLE + "image-1.jpg", self.page.read_text())
        self.assertIn("articles/2607-12246v1/", (self.root / "index.html").read_text())
        with Image.open(self.page.parent / "image-1.jpg") as image:
            self.assertEqual(image.mode, "RGB")
            self.assertFalse(image.info.get("progressive"))
        self.assertEqual([call.args[0] for call in self.session.get.call_args_list],
                         [ARTICLE, ARTICLE + "image-1.jpg"])
        self.assertEqual(self.session.post.call_args.args, (ADD_URL,))
        self.assertEqual(self.session.post.call_args.kwargs["data"], {
            "url": ARTICLE, "title": "Test paper"
        })

    def test_save_rejects_stale_public_copy_without_contacting_instapaper(self):
        self.assertEqual(main([*self.options, "build", SOURCE]), 0, self.errors.getvalue())
        self.session.get.return_value.content = b"stale"
        self.assertEqual(main([*self.options, "save", "2607.12246v1"]), 1)
        self.assertIn("differs from the local build", self.errors.getvalue())
        self.session.post.assert_not_called()
        self.assertEqual(self.fetch.call_count, 3)

    def test_failed_conversion_keeps_previous_build(self):
        self.assertEqual(main([*self.options, "build", SOURCE]), 0, self.errors.getvalue())
        previous = self.page.read_bytes()
        self.fetch.side_effect = ValueError("arXiv did not return semantic HTML")
        self.assertEqual(main([*self.options, "build", SOURCE]), 1)
        self.assertEqual(self.page.read_bytes(), previous)
