import io
import json
import base64
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.management import call_command, CommandError
from django.test import TestCase, override_settings
from django.urls import reverse

from .management.commands import seed_portfolio
from .management.commands.seed_portfolio import PROJECTS
from .models import PortfolioProfile, Project, Skill, validate_links, validate_static_image, validate_static_pdf


@override_settings(DEBUG=True)
class PortfolioTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_portfolio", stdout=io.StringIO())

    def test_required_pages_and_current_project_stories_are_public(self):
        for name in ["home", "projects", "about", "skills", "resume", "contact"]:
            with self.subTest(page=name):
                self.assertEqual(self.client.get(reverse(f"portfolio:{name}")).status_code, 200)
        section_ids = ["business-problem", "tools", "features", "role", "challenge", "learning", "visual", "links"]
        for title, slug, _ in PROJECTS:
            response = self.client.get(reverse("portfolio:project_detail", args=[slug]))
            self.assertContains(response, title)
            self.assertContains(response, "01 / Project title")
            self.assertContains(response, "02 / One-sentence summary")
            for section_id in section_ids:
                self.assertContains(response, f'id="{section_id}"')

    def test_seed_is_idempotent_and_preserves_user_edits(self):
        project = Project.objects.get(slug="n8n-agent-workflow")
        project.summary = "My verified description."
        project.is_placeholder = False
        project.save()
        profile = PortfolioProfile.objects.get()
        profile.display_name = "A real name"
        profile.save()
        call_command("seed_portfolio", stdout=io.StringIO())
        project.refresh_from_db()
        profile.refresh_from_db()
        self.assertEqual(Project.objects.count(), len(PROJECTS))
        self.assertEqual(project.summary, "My verified description.")
        self.assertFalse(project.is_placeholder)
        self.assertEqual(profile.display_name, "A real name")
        self.assertEqual(PortfolioProfile.objects.count(), 1)

    def test_approved_personal_content_and_public_assets(self):
        profile = PortfolioProfile.objects.get()
        self.assertFalse(profile.is_placeholder)
        self.assertEqual(profile.display_name, "Hui Wang")
        self.assertEqual(Skill.objects.count(), len(seed_portfolio.SKILLS))
        self.assertFalse(Skill.objects.filter(is_placeholder=True).exists())
        self.assertEqual(profile.portrait, "images/profile/hui-wang.jpg")
        self.assertEqual(profile.resume, "documents/hui-wang-cv.pdf")
        contact = self.client.get("/contact/")
        self.assertContains(contact, 'href="https://www.linkedin.com/in/hui-wang2005/"')
        self.assertContains(contact, 'href="mailto:hui_wang4@baylor.edu"')
        self.assertNotContains(contact, "GitHub")
        resume = self.client.get("/resume/")
        self.assertContains(resume, 'href="/static/documents/hui-wang-cv.pdf" download')
        self.assertContains(resume, 'src="/static/documents/hui-wang-cv.png"')
        self.assertContains(resume, 'class="resume-full-preview"')
        self.assertContains(self.client.get("/about/"), 'src="/static/images/profile/hui-wang.jpg"')
        self.assertContains(self.client.get("/resume/"), "Expected graduation: May 2027")
        for path in ["/", "/about/", "/skills/", "/resume/", "/contact/"]:
            response = self.client.get(path)
            self.assertNotContains(response, "[PLACEHOLDER:")
            self.assertNotContains(response, "[Your name]")
            self.assertNotContains(response, "3.88")
            self.assertNotContains(response, "GPA")

    def test_filter_and_empty_category(self):
        response = self.client.get(reverse("portfolio:projects"), {"category": "AI agents"})
        self.assertQuerySetEqual(response.context["projects"], [Project.objects.get(slug="langchain-agent")])
        response = self.client.get(reverse("portfolio:projects"), {"category": "Unknown"})
        self.assertContains(response, "No projects here yet.")

    def test_unknown_project_returns_404(self):
        self.assertEqual(self.client.get("/projects/not-a-project/").status_code, 404)

    def test_authentication_protects_admin(self):
        for url in ["/admin/", "/admin/portfolio/project/", "/admin/portfolio/skill/add/"]:
            self.assertRedirects(self.client.get(url), "/admin/login/?next=" + url)
        user = get_user_model().objects.create_user("viewer", password="test-only-password-973")
        self.client.force_login(user)
        self.assertEqual(self.client.get("/admin/").status_code, 302)

    def test_admin_can_edit_and_public_page_reflects_change(self):
        user = get_user_model().objects.create_superuser("editor", "", "test-only-password-973")
        self.assertTrue(self.client.login(username="editor", password="test-only-password-973"))
        project = Project.objects.get(slug="n8n-agent-workflow")
        data = {field: getattr(project, field) for field in [
            "title", "slug", "summary", "description", "category", "business_problem",
            "tools_used", "key_features", "role", "challenges", "lessons_learned", "sort_order",
        ]}
        data.update(summary="Verified contribution from the editor.", links="[]", featured="on", is_placeholder="on", _save="Save")
        response = self.client.post(reverse("admin:portfolio_project_change", args=[project.pk]), data)
        self.assertEqual(response.status_code, 302)
        self.assertContains(self.client.get(project.get_absolute_url()), data["summary"])
        self.assertEqual(self.client.get("/admin/portfolio/portfolioprofile/1/change/").status_code, 200)

    def test_skill_content_is_grouped_and_escaped(self):
        Skill.objects.create(name="<script>alert(1)</script>", category="Development", description="Actual example.", is_placeholder=False)
        response = self.client.get(reverse("portfolio:skills"))
        self.assertContains(response, "Development")
        self.assertContains(response, "Actual example.")
        self.assertContains(response, "&lt;script&gt;")
        self.assertNotContains(response, "<script>alert(1)</script>")

    def test_profile_content_updates_personal_pages(self):
        profile = PortfolioProfile.objects.get()
        profile.about = "Verified background."
        profile.email = "portfolio@example.com"
        profile.save()
        self.assertContains(self.client.get("/about/"), profile.about)
        self.assertContains(self.client.get("/contact/"), 'href="mailto:portfolio@example.com"')
        self.assertContains(self.client.get("/resume/"), f'href="/static/{profile.resume}" download')

    def test_links_reject_invalid_shapes_and_unsafe_schemes(self):
        for invalid in [{}, "https://example.com", [None], [{"label": "", "url": "https://example.com"}], [{"label": "Bad", "url": "javascript:alert(1)"}]]:
            with self.subTest(value=invalid), self.assertRaises(ValidationError):
                validate_links(invalid)
        validate_links([{"label": "Demo", "url": "https://example.com/demo"}])

    def test_admin_rejects_unsafe_project_links(self):
        user = get_user_model().objects.create_superuser("editor", "", "test-only-password-973")
        self.client.force_login(user)
        response = self.client.post("/admin/portfolio/project/add/", {
            "links": json.dumps([{"label": "Bad", "url": "javascript:alert(1)"}]),
        })
        self.assertEqual(response.status_code, 200)
        self.assertIn("links", response.context["adminform"].form.errors)

    def test_templates_use_static_paths_for_images_portrait_and_pdf(self):
        with TemporaryDirectory() as static_dir, override_settings(STATICFILES_DIRS=[static_dir]):
            root = Path(static_dir)
            (root / "images").mkdir()
            (root / "documents").mkdir()
            (root / "images/test.png").write_bytes(base64.b64decode(
                "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jU1kAAAAASUVORK5CYII="))
            (root / "documents/resume.pdf").write_bytes(b"%PDF-1.4\n%%EOF")
            project = Project.objects.first()
            project.image = "images/test.png"
            project.full_clean()
            project.save()
            profile = PortfolioProfile.objects.get()
            profile.resume = "documents/resume.pdf"
            profile.portrait = "images/test.png"
            profile.full_clean()
            profile.save()
            self.assertContains(self.client.get(project.get_absolute_url()), 'src="/static/images/test.png"')
            self.assertContains(self.client.get("/projects/"), 'src="/static/images/test.png"')
            self.assertContains(self.client.get("/about/"), 'src="/static/images/test.png"')
            self.assertContains(self.client.get("/resume/"), 'href="/static/documents/resume.pdf" download')

    def test_media_routes_are_removed(self):
        for url in ["/media/projects/no-file.png", "/media/resume/not-published.pdf"]:
            self.assertEqual(self.client.get(url).status_code, 404)

    def test_static_paths_reject_traversal_urls_wrong_types_and_missing_files(self):
        for invalid in ["../secret.png", "/images/a.png", "https://example.com/a.png", "images\\a.png", "static/images/a.png", "images/file.html", "images/missing.png"]:
            with self.subTest(path=invalid), self.assertRaises(ValidationError):
                validate_static_image(invalid)
        with self.assertRaises(ValidationError):
            validate_static_pdf("images/a.png")

    def test_sync_updates_seed_content_and_removes_nonseeded_rows(self):
        project = Project.objects.first()
        project.summary = "Only a local draft."
        project.save()
        project.pk = None
        project.slug = "extra-project"
        project.save()
        Skill.objects.create(name="Local-only skill", category="Drafts")
        PortfolioProfile.objects.update(display_name="Local-only profile")
        overrides = {**seed_portfolio.PROJECT_CONTENT, "n8n-agent-workflow": {"summary": "Updated seed copy."}}
        skills = [{"name": "[PLACEHOLDER: Verified skill]", "category": "[PLACEHOLDER: Category]"}]
        with patch.object(seed_portfolio, "PROJECT_CONTENT", overrides), patch.object(seed_portfolio, "SKILLS", skills):
            call_command("seed_portfolio", sync=True, stdout=io.StringIO())
            call_command("seed_portfolio", sync=True, stdout=io.StringIO())
        self.assertEqual(Project.objects.count(), len(PROJECTS))
        self.assertEqual(Project.objects.get(slug="n8n-agent-workflow").summary, "Updated seed copy.")
        self.assertEqual(PortfolioProfile.objects.get().display_name, seed_portfolio.PROFILE_CONTENT["display_name"])
        self.assertEqual(list(Skill.objects.values_list("name", flat=True)), [skills[0]["name"]])

    def test_sync_rejects_missing_static_assets_and_rolls_back(self):
        project = Project.objects.get(slug="n8n-agent-workflow")
        original_summary = project.summary
        overrides = {**seed_portfolio.PROJECT_CONTENT, "n8n-agent-workflow": {"summary": "Should roll back."}, "langchain-agent": {"image": "images/missing.png"}}
        with patch.object(seed_portfolio, "PROJECT_CONTENT", overrides), self.assertRaises(CommandError):
            call_command("seed_portfolio", sync=True, stdout=io.StringIO())
        project.refresh_from_db()
        self.assertEqual(project.summary, original_summary)

    def test_placeholder_banner_disappears_after_all_content_is_verified(self):
        self.assertNotContains(self.client.get("/"), "Course portfolio in progress.")
        PortfolioProfile.objects.update(is_placeholder=True)
        self.assertContains(self.client.get("/"), "Course portfolio in progress.")
        Project.objects.update(is_placeholder=False)
        PortfolioProfile.objects.update(is_placeholder=False)
        self.assertNotContains(self.client.get("/"), "Course portfolio in progress.")

    def test_removed_chatbot_stays_out_of_seed_and_public_navigation(self):
        self.assertEqual(Project.objects.count(), len(PROJECTS))
        project = Project.objects.first()
        project.pk = None
        project.slug = "chatbot"
        project.title = "Chatbot Project"
        project.save()
        call_command("seed_portfolio", sync=True, stdout=io.StringIO())
        call_command("seed_portfolio", stdout=io.StringIO())
        self.assertFalse(Project.objects.filter(slug="chatbot").exists())
        self.assertEqual(Project.objects.count(), len(PROJECTS))
        self.assertEqual(self.client.get("/projects/chatbot/").status_code, 404)
        for path in ["/", "/projects/"] + [p.get_absolute_url() for p in Project.objects.all()]:
            response = self.client.get(path)
            self.assertEqual(response.status_code, 200)
            self.assertNotContains(response, "/projects/chatbot/")
            self.assertNotContains(response, "www.chatbase.co")
            self.assertNotContains(response, "BU-BIZ Helper")


@override_settings(DEBUG=True)
class AceHandyManTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_portfolio", stdout=io.StringIO())

    def test_original_form_is_exclusive_to_acehandyman(self):
        response = self.client.get("/projects/n8n-agent-workflow/")
        self.assertContains(response, "viewform?embedded=true")
        self.assertContains(response, "Open Service Request Form")
        self.assertContains(response, "Live processing depends on n8n staying online.")
        self.assertContains(response, "acehandyman-workflow.png")
        self.assertNotContains(response, "[PLACEHOLDER:")
        self.assertNotContains(self.client.get("/projects/pickleball-league/"), "viewform?embedded=true")
        self.assertNotContains(self.client.get("/projects/langchain-agent/"), "acehandyman")

    def test_download_is_inactive_and_has_no_credentials_or_private_links(self):
        import re
        response = self.client.get(reverse("portfolio:acehandyman_download"))
        self.assertEqual(response.status_code, 200)
        self.assertIn('attachment;', response['Content-Disposition'])
        text = b"".join(response.streaming_content).decode()
        workflow = json.loads(text)
        self.assertFalse(workflow["active"])
        self.assertEqual(workflow["pinData"], {})
        self.assertEqual(len(workflow["nodes"]), 26)
        self.assertNotIn('credentials', text)
        self.assertNotIn('webhookId', text)
        self.assertNotIn('https://', text)
        self.assertNotIn('http://', text)
        self.assertNotIn('sk-', text)
        self.assertEqual(set(re.findall(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}", text)), {"demo@example.invalid"})
        names = {node["name"] for node in workflow["nodes"]}
        for source, outputs in workflow['connections'].items():
            self.assertIn(source, names)
            for branches in outputs.values():
                for branch in branches:
                    for edge in branch:
                        self.assertIn(edge['node'], names)
        trigger = next(n for n in workflow['nodes'] if n['name'] == 'Google Sheets Trigger')
        self.assertEqual(trigger['parameters']['event'], 'rowAdded')
        self.assertEqual(trigger['parameters']['documentId']['value'], 'REPLACE_WITH_SPREADSHEET_ID')
