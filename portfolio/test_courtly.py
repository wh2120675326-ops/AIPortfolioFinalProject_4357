"""A standalone case study with authentic source excerpts and a separate live app."""
import hashlib
import io
import json

from django.conf import settings
from django.core.management import call_command
from django.test import SimpleTestCase, TestCase, override_settings

from .courtly_content import LIVE_URL, PROJECT, TITLE
from .management.commands.seed_portfolio import PROJECTS
from .models import Project


class CourtlyEvidenceTests(SimpleTestCase):
    def test_reviewed_screenshots_are_intact(self):
        evidence = json.loads((settings.BASE_DIR / "portfolio/courtly_evidence.json").read_text())
        self.assertEqual(len(evidence["screenshots"]), 4)
        for item in evidence["screenshots"]:
            screenshot = settings.BASE_DIR / "static" / item["file"]
            self.assertEqual(hashlib.sha256(screenshot.read_bytes()).hexdigest(), item["sha256"])
            original = settings.BASE_DIR / "PickleBall League" / item["source"]
            if original.exists():
                self.assertEqual(original.read_bytes(), screenshot.read_bytes())

    def test_excerpts_are_exact_source_slices_when_original_is_present(self):
        root = settings.BASE_DIR / "PickleBall League"
        if not root.exists():
            self.skipTest("The independent source project is deliberately not required in deployment.")
        evidence = json.loads((settings.BASE_DIR / "portfolio/courtly_evidence.json").read_text())
        self.assertEqual(len(evidence["snippets"]), 4)
        for snippet in evidence["snippets"]:
            lines = (root / snippet["file"]).read_text().splitlines()
            self.assertEqual(snippet["code"], "\n".join(lines[snippet["start_line"] - 1:snippet["end_line"]]))
        for file, digest in evidence["source_sha256"].items():
            self.assertEqual(hashlib.sha256((root / file).read_bytes()).hexdigest(), digest)


@override_settings(DEBUG=True)
class CourtlyPageTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_portfolio", stdout=io.StringIO())

    def test_page_covers_required_story_and_launches_separate_application(self):
        response = self.client.get("/projects/pickleball-league/")
        self.assertContains(response, TITLE)
        for section in ["overview", "business-problem", "features", "tools", "architecture", "process", "code", "challenge", "learning", "visual", "role", "links"]:
            self.assertContains(response, f'id="{section}"')
        self.assertContains(response, f'href="{LIVE_URL}" target="_blank" rel="noopener noreferrer"', count=2)
        self.assertContains(response, "Launch Live Demo")
        self.assertContains(response, "Original local demo captures")
        self.assertNotContains(response, "iframe")
        self.assertNotContains(response, "[PLACEHOLDER:")
        self.assertNotContains(response, "Campus SkillSwap")

    def test_old_address_redirects_to_the_real_project(self):
        response = self.client.get("/projects/campus-skillswap/")
        self.assertRedirects(response, "/projects/pickleball-league/", status_code=301)

    def test_legacy_seed_reuses_identity_without_adding_a_project(self):
        project = Project.objects.get(slug="pickleball-league")
        original_id = project.pk
        project.slug = "campus-skillswap"
        project.save()
        call_command("seed_portfolio", stdout=io.StringIO())
        self.assertEqual(Project.objects.count(), len(PROJECTS))
        self.assertEqual(Project.objects.get(slug="pickleball-league").pk, original_id)
        call_command("seed_portfolio", sync=True, stdout=io.StringIO())
        self.assertEqual(Project.objects.count(), len(PROJECTS))
        project.refresh_from_db()
        self.assertEqual(project.title, TITLE)
        self.assertEqual(project.links, PROJECT["links"])
        self.assertFalse(project.is_placeholder)

    def test_gallery_is_isolated_and_still_has_native_image_links(self):
        response = self.client.get("/projects/pickleball-league/")
        self.assertContains(response, "data-courtly-image", count=5)
        self.assertContains(response, 'href="/static/images/projects/courtly/dashboard.jpg"')
        for slug in ["n8n-agent-workflow", "langchain-agent", "machine-learning", "google-ai-studio-media"]:
            self.assertNotContains(self.client.get(f"/projects/{slug}/"), "courtly-gallery.js")

    def test_code_is_text_not_a_runtime_integration(self):
        from django.test import override_settings
        with override_settings(TEMPLATES=settings.TEMPLATES):
            response = self.client.get("/projects/pickleball-league/")
        self.assertContains(response, "if mode == &#x27;per_team&#x27; and n * count % 2:")
        self.assertContains(response, "AI-assisted setup, QR access, and additional reporting remain optional future work.")
        self.assertContains(response, "does not guarantee a globally optimal season schedule")
        self.assertNotContains(response, ".demo-credentials")
        self.assertNotContains(response, ".local-secret")
