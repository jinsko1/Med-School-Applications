import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from check_indexing_policy import validate_html, validate_site


class IndexingPolicyTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.meta = "".join(
            f'<meta name="{name}" content="noindex, nofollow, nosnippet, noimageindex">'
            for name in ("robots", "googlebot", "bingbot")
        )
        self.html = f"<!doctype html><html><head>{self.meta}</head><body>Essay</body></html>"
        (self.root / "index.html").write_text(self.html)
        (self.root / "robots.txt").write_text(
            "User-agent: *\nDisallow: /*.json\nDisallow: /*.xml\nDisallow: /*.pdf\n"
        )

    def test_compliant_site_passes(self):
        self.assertEqual(validate_site(self.root), 1)

    def test_every_page_including_aliases_is_checked(self):
        (self.root / "essays.html").write_text("<html><head></head><body>Redirect</body></html>")
        with self.assertRaisesRegex(ValueError, "essays.html"):
            validate_site(self.root)

    def test_noindex_in_body_does_not_count(self):
        with self.assertRaises(ValueError):
            validate_html(f"<head></head><body>{self.meta}</body>", "essay.html")

    def test_specific_agent_cannot_opt_into_indexing(self):
        with self.assertRaises(ValueError):
            validate_html(self.html.replace('name="bingbot" content="noindex', 'name="bingbot" content="index'), "essay.html")

    def test_blanket_crawl_block_is_rejected(self):
        (self.root / "robots.txt").write_text("User-agent: *\nDisallow: /\n")
        with self.assertRaisesRegex(ValueError, "read the HTML"):
            validate_site(self.root)

    def test_search_data_cannot_be_unblocked(self):
        (self.root / "robots.txt").write_text("User-agent: *\nDisallow:\n")
        with self.assertRaisesRegex(ValueError, "raw JSON"):
            validate_site(self.root)

    def test_sitemap_or_rss_cannot_reappear(self):
        (self.root / "sitemap.xml").write_text("<urlset />")
        with self.assertRaisesRegex(ValueError, "Sitemap/RSS"):
            validate_site(self.root)


if __name__ == "__main__":
    unittest.main()
