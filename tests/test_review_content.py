import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from build_review_content import export_site, publish_output, read_draft
from check_indexing_policy import validate_site


PROJECT = Path(__file__).resolve().parents[1]


class ReviewContentTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        schools = []
        for slug, name in [("alpha", "Alpha School"), ("beta", "Beta School")]:
            schools.append({
                "slug": slug, "name": name, "official_url": "https://example.org/" + slug,
                "prompts": [{"title": "Service", "limit": "250 words"}, {"title": "Why this school", "limit": "200 words"}],
                "estimated_admit_chance_percent": 5,
                "estimated_admit_chance_label": "possible",
                "estimated_admit_chance_basis": "Old heuristic",
            })
            self.write(f"schools/{slug}/research.md", "DO NOT PUBLISH local planning notes")
            self.write(f"schools/{slug}/essays/prompt-02.draft.md", "# My independent essay\n\nIndividual answer.")
        self.write("essays/shared-drafts/service.draft.md", "# Shared service draft\n\nShared answer, unchanged at its source.")
        self.write("essays/primary/statement.draft.md", "# Personal Statement Draft\n\nMy actual personal statement.")
        self.write("essays/primary/statement.md", "5,300 characters including spaces\nDO NOT PUBLISH prompt packet")
        self.write("amcas.pdf", "DO NOT PUBLISH private AMCAS report")
        members = []
        for slug in ("alpha", "beta"):
            draft = self.root / f"schools/{slug}/essays/prompt-01.draft.md"
            draft.symlink_to("../../../essays/shared-drafts/service.draft.md")
            members.append({"school": slug.title(), "school_slug": slug, "prompt_title": "Service",
                            "draft_path": draft.relative_to(self.root).as_posix()})
        self.write_json("schools.json", schools)
        self.write_json("shared_essay_groups.json", [{"shared_draft": "essays/shared-drafts/service.draft.md", "members": members}])
        self.write_json("school_application_status.json", {"alpha": {"status": "interviewed", "interviewed_on": "2026-10-22"},
                                                          "beta": {"status": "rejected", "reported_on": "2026-12-01"}})
        self.write_json("school_completion_status.json", {"alpha": {"secondary_essays": "complete"}})
        self.write_json("secondary_portals.json", {"alpha": {"url": "https://example.org/portal#/login"}})
        self.write_json("admissions_reference_rates.json", {"alpha": {
            "offers": 4, "interviews": 10, "year": 2025, "population": "overall pool",
            "limitations": "A cohort benchmark, not a personal probability.", "checked_on": "2026-12-01",
            "sources": [{"label": "Source", "url": "https://example.org/rate"}],
        }})

    def write(self, path, content):
        destination = self.root / path
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(content)

    def write_json(self, name, data):
        self.write("data/" + name, json.dumps(data))

    def generated(self, path):
        return (self.root / ".review-build/content" / path).read_text()

    def test_content_preserves_sources_and_excludes_private_material(self):
        draft = self.root / "essays/shared-drafts/service.draft.md"
        before = draft.read_bytes(), draft.stat().st_mtime_ns
        result = export_site(self.root)
        self.assertEqual((result["schools"], result["essays"]), (2, 5))
        self.assertEqual(before, (draft.read_bytes(), draft.stat().st_mtime_ns))
        home = self.generated("_index.md")
        self.assertNotIn("review-progress", home)
        self.assertIn("~40%", home)
        self.assertIn("0%", home)
        self.assertIn('review-status "rejected"', home)
        primary = self.generated("primary/statement.draft.md")
        self.assertIn("/essays/primary/statement.draft.html", primary)
        self.assertIn("5,300 characters including spaces", primary)
        self.assertIn("4 words / 29 characters", primary)
        self.assertEqual(primary.count("# Personal Statement"), 1)
        secondary = self.generated("schools/alpha/prompt-01.draft.md")
        self.assertIn("/schools/alpha/essays/prompt-01.draft.html", secondary)
        self.assertIn("Shared essay: schools using this source", secondary)
        self.assertIn("/schools/beta/essays/prompt-01.draft.html", secondary)
        self.assertNotIn("2026-12-01", self.generated("schools/beta/_index.md"))
        for output in (self.root / ".review-build/content").rglob("*.md"):
            self.assertNotIn("DO NOT PUBLISH", output.read_text())
        self.assertIn("portal#/login", self.generated("schools/alpha/_index.md"))

    def test_identical_export_does_not_rewrite_pages(self):
        export_site(self.root)
        path = self.root / ".review-build/content/_index.md"
        before = path.stat().st_mtime_ns
        self.assertEqual(export_site(self.root)["written_pages"], 0)
        self.assertEqual(path.stat().st_mtime_ns, before)

    def test_interview_hold_date_is_shown_on_overview_school_and_essays(self):
        self.write_json("school_application_status.json", {
            "alpha": {"status": "interview_hold", "hold_on": "2026-10-16"},
            "beta": {"status": "interview_hold", "hold_on": "2026-11-02"},
        })
        export_site(self.root)
        for slug, event_date in [("alpha", "2026-10-16"), ("beta", "2026-11-02")]:
            for path in ("_index.md", f"schools/{slug}/_index.md", f"schools/{slug}/prompt-01.draft.md"):
                content = self.generated(path)
                self.assertIn('review-status "interview-hold" "Interview Hold"', content)
                self.assertIn(event_date, content)
                self.assertNotIn('review-status "interviewed"', content)
                self.assertNotIn('review-status "rejected"', content)

    def test_offloaded_flag_does_not_hide_readable_essay(self):
        with patch("build_review_content.Path.stat", return_value=SimpleNamespace(st_flags=0x40000000)), \
             patch("build_review_content.subprocess.run", return_value=SimpleNamespace(stdout="Actual essay text")):
            self.assertEqual(read_draft(Path("essay.md")), ("Actual essay text", False))

    def test_unreadable_offloaded_essay_has_bounded_attempt(self):
        with patch("build_review_content.Path.stat", return_value=SimpleNamespace(st_flags=0x40000000)), \
             patch("build_review_content.subprocess.run", side_effect=subprocess.TimeoutExpired("cat", 3)) as run:
            text, unavailable = read_draft(Path("essay.md"))
            self.assertTrue(unavailable)
            self.assertIn("offloaded to iCloud", text)
            self.assertEqual(run.call_args.kwargs["timeout"], 3)

    def test_targeted_shared_edit_updates_both_schools(self):
        export_site(self.root)
        untouched = self.root / ".review-build/content/schools/beta/prompt-02.draft.md"
        before = untouched.stat().st_mtime_ns
        self.write("essays/shared-drafts/service.draft.md", "# Shared service draft\n\nUpdated common answer.")
        result = export_site(self.root, [self.root / "schools/alpha/essays/prompt-01.draft.md"])
        self.assertEqual(result["updated_drafts"], 2)
        for slug in ("alpha", "beta"):
            self.assertIn("Updated common answer.", self.generated(f"schools/{slug}/prompt-01.draft.md"))
        self.assertEqual(untouched.stat().st_mtime_ns, before)

    def test_removed_school_pages_are_pruned(self):
        export_site(self.root)
        schools = json.loads((self.root / "data/schools.json").read_text())
        self.write_json("schools.json", schools[:1])
        export_site(self.root)
        self.assertFalse((self.root / ".review-build/content/schools/beta/_index.md").exists())
        self.assertFalse((self.root / ".review-build/content/schools/beta/prompt-01.draft.md").exists())

    def test_invalid_target_does_not_modify_existing_export(self):
        export_site(self.root)
        before = self.generated("_index.md")
        with self.assertRaises(ValueError):
            export_site(self.root, [self.root / "schools/missing"])
        self.assertEqual(self.generated("_index.md"), before)

    def test_publish_removes_stale_owned_pages_but_preserves_user_assets(self):
        export_site(self.root)
        self.write("review/schools/retired/index.html", "Old generated school")
        self.write("review/custom.txt", "User-owned file")
        staging = self.root / ".review-build/public"
        self.write(".review-build/public/index.html", "Fresh Hugo output")
        publish_output(self.root, staging)
        self.assertFalse((self.root / "review/schools/retired/index.html").exists())
        self.assertEqual((self.root / "review/custom.txt").read_text(), "User-owned file")
        output = self.root / "review/index.html"
        before = output.stat().st_mtime_ns
        publish_output(self.root, staging)
        self.assertEqual(output.stat().st_mtime_ns, before)

    def test_publish_restores_production_html_after_a_live_preview(self):
        export_site(self.root)
        staging = self.root / ".review-build/public"
        self.write(".review-build/public/index.html", "Production HTML")
        publish_output(self.root, staging)
        self.write("review/index.html", "Development HTML with live reload")
        publish_output(self.root, staging)
        self.assertEqual((self.root / "review/index.html").read_text(), "Production HTML")

    @unittest.skipUnless(shutil.which("hugo"), "Hugo not installed")
    def test_hugo_book_builds_legacy_urls_search_and_statuses(self):
        export_site(self.root)
        output = self.root / "public"
        command = [shutil.which("hugo"), "--source", str(PROJECT / "site"),
                   "--contentDir", str(self.root / ".review-build/content"),
                   "--destination", str(output), "--cacheDir", str(self.root / "cache"), "--minify"]
        result = subprocess.run(command, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        home = (output / "index.html").read_text()
        self.assertIn("book-menu", home)
        self.assertIn("review-status-rejected", home)
        self.assertNotIn("<progress", home)
        self.assertIn("noindex, nofollow", home)
        self.assertTrue((output / "essays.html").exists())
        self.assertTrue((output / "essays/primary/statement.draft.html").exists())
        self.assertTrue((output / "schools/alpha/essays/prompt-01.draft.html").exists())
        self.assertTrue((output / "schools/alpha/research/index.html").exists())
        self.assertTrue(list(output.glob("*.search-data.*.json")))
        self.assertFalse((output / "mermaid.min.js").exists())
        self.assertFalse((output / "katex").exists())
        self.assertFalse(list(output.rglob("*.pdf")))
        self.assertGreater(validate_site(output), 5)

    def test_inferred_prompt_is_labeled_without_publishing_guessed_question(self):
        schools = json.loads((self.root / "data/schools.json").read_text())
        schools[0]["prompts"][0].update(prompt_inferred=True, prompt="Unverified guessed question")
        self.write_json("schools.json", schools)
        export_site(self.root)
        essay = self.generated("schools/alpha/prompt-01.draft.md")
        self.assertIn("Prompt inferred from the supplied essay", essay)
        self.assertNotIn("Unverified guessed question", essay)
        self.assertIn("(inferred prompt)", self.generated("schools/alpha/_index.md"))


if __name__ == "__main__":
    unittest.main()
