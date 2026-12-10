"""Original preservation, truthful attribution, and self-contained media presentation."""
import hashlib
import io
import json
import xml.etree.ElementTree as ET
import zipfile

from django.conf import settings
from django.contrib.staticfiles import finders
from django.core.management import call_command
from django.test import SimpleTestCase, TestCase, override_settings

from . import aistudio_content as content


class StudioArtifactTests(SimpleTestCase):
    def test_original_files_and_download_archive_match_manifest(self):
        manifest = json.loads((settings.BASE_DIR / "portfolio/aistudio_manifest.json").read_text())
        self.assertEqual(len(manifest["original_files"]), 4)
        with zipfile.ZipFile(settings.BASE_DIR / "static/downloads/aistudio-originals.zip") as archive:
            self.assertEqual(len(archive.namelist()), 5)
            for name, digest in manifest["original_files"].items():
                original = (settings.BASE_DIR / "AIStudio" / name).read_bytes()
                self.assertEqual(hashlib.sha256(original).hexdigest(), digest)
                self.assertEqual(archive.read("AIStudio/" + name), original)

    def test_all_eight_images_are_exact_embedded_originals(self):
        manifest = json.loads((settings.BASE_DIR / "portfolio/aistudio_manifest.json").read_text())
        self.assertEqual(len(manifest["images"]), 8)
        for name, source in manifest["images"].items():
            with zipfile.ZipFile(settings.BASE_DIR / "AIStudio" / source["document"]) as document:
                image = document.read(source["member"])
            exported = (settings.BASE_DIR / "static/images/projects/aistudio" / name).read_bytes()
            self.assertEqual(exported, image)
            self.assertEqual(hashlib.sha256(exported).hexdigest(), source["sha256"])

    def test_original_prompts_match_document_text(self):
        with zipfile.ZipFile(settings.BASE_DIR / "AIStudio/Example 1.docx") as document:
            root = ET.fromstring(document.read("word/document.xml"))
        ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
        paragraphs = ["".join(t.text or "" for t in p.findall(".//w:t", ns)).strip()
                      for p in root.findall(".//w:p", ns)]
        normalize = lambda text: " ".join(text.split())
        def between(start, end):
            return normalize(" ".join(paragraphs[paragraphs.index(start) + 1:paragraphs.index(end)]))
        self.assertEqual(normalize(content.ORIGINAL_PROMPT), between("Original Prompt", "Original Result"))
        self.assertEqual(normalize(content.REVISED_PROMPT), between("Revised Prompt", "Improved Result"))

    def test_playback_copy_is_recorded_and_all_display_assets_exist(self):
        manifest = json.loads((settings.BASE_DIR / "portfolio/aistudio_manifest.json").read_text())
        playback = manifest["playback"]
        self.assertEqual(playback["codecs"], ["h264", "aac"])
        self.assertAlmostEqual(playback["duration_seconds"], 50.633333, places=1)
        self.assertEqual(hashlib.sha256((settings.BASE_DIR / "static" / playback["path"]).read_bytes()).hexdigest(), playback["sha256"])
        for item in content.POSTERS + content.CHARACTERS:
            self.assertTrue(finders.find(item["file"]))


@override_settings(DEBUG=True)
class StudioPageTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_portfolio", stdout=io.StringIO())

    def test_page_has_gallery_player_project_sections_and_no_placeholder(self):
        response = self.client.get("/projects/google-ai-studio-media/")
        self.assertContains(response, "The Fifth Signal")
        self.assertContains(response, "Google AI Studio Media Project")
        self.assertContains(response, "data-aistudio-image", count=9)
        self.assertContains(response, "<video ", count=1)
        self.assertContains(response, "controls playsinline preload=\"metadata\"")
        self.assertNotContains(response, "<audio")
        self.assertNotContains(response, "autoplay")
        self.assertNotContains(response, "[PLACEHOLDER:")
        for section in ["business-problem", "tools", "features", "role", "challenge", "learning", "visual", "links", "prompt-engineering"]:
            self.assertContains(response, f'id="{section}"')

    def test_attribution_and_reconstruction_are_explicit(self):
        response = self.client.get("/projects/google-ai-studio-media/")
        self.assertContains(response, "My main contribution was generating most of the video material.")
        self.assertContains(response, "I was not responsible for the main editing work.")
        self.assertContains(response, "Reconstructed Prompt Example")
        self.assertContains(response, "not an original production prompt")
        self.assertContains(response, "Jianying — video editing within the team")
        self.assertContains(response, "Doubao — additional video generation")
        for omitted in ["Gemini API", "$100 million", "30 second", "two Prompt"]:
            self.assertNotContains(response, omitted)

    def test_gallery_is_exclusive_and_links_work_without_javascript(self):
        response = self.client.get("/projects/google-ai-studio-media/")
        self.assertContains(response, 'href="/static/images/projects/aistudio/hero-poster.png"')
        self.assertContains(response, 'href="/static/downloads/aistudio-originals.zip" download')
        for slug in ["langchain-agent", "machine-learning", "n8n-agent-workflow", "pickleball-league"]:
            self.assertNotContains(self.client.get(f"/projects/{slug}/"), "aistudio-gallery.js")

    def test_seed_includes_real_campaign_and_contribution(self):
        from .models import Project
        project = Project.objects.get(slug="google-ai-studio-media")
        self.assertFalse(project.is_placeholder)
        self.assertEqual(project.image, content.PROJECT["image"])
        self.assertEqual(project.role, content.PROJECT["role"])
