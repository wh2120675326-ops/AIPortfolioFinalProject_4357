from pathlib import PurePosixPath

from django.contrib.staticfiles import finders
from django.core.exceptions import ValidationError
from django.core.validators import URLValidator
from django.db import models
from django.urls import reverse


def validate_static_path(value, extensions):
    path = PurePosixPath(value)
    if (path.is_absolute() or ".." in path.parts or "\\" in value
            or ":" in value or value.startswith("static/")
            or path.suffix.lower() not in extensions):
        raise ValidationError("Use a relative static path, such as images/projects/chatbot.png or documents/resume.pdf.")
    if not finders.find(value):
        raise ValidationError("File not found. Add the file under static/ before referencing it.")


def validate_static_image(value):
    validate_static_path(value, {".png", ".jpg", ".jpeg", ".webp"})


def validate_static_pdf(value):
    validate_static_path(value, {".pdf"})


def validate_links(value):
    if not isinstance(value, list):
        raise ValidationError('Use a list: [{"label": "GitHub", "url": "https://…"}].')
    validator = URLValidator(schemes=["https", "http"])
    for link in value:
        if not isinstance(link, dict) or not isinstance(link.get("label"), str) or not link["label"].strip():
            raise ValidationError("Every link needs a nonempty label and an http(s) URL.")
        if not isinstance(link.get("url"), str):
            raise ValidationError("Every link needs an http(s) URL.")
        validator(link["url"])


class Project(models.Model):
    title = models.CharField(max_length=200)
    slug = models.SlugField(unique=True, max_length=220)
    summary = models.CharField("one-sentence summary", max_length=400)
    description = models.TextField(blank=True)
    category = models.CharField(max_length=80)
    business_problem = models.TextField()
    tools_used = models.TextField(help_text="One tool per line.")
    key_features = models.TextField(help_text="One feature per line.")
    role = models.TextField("your role / contribution")
    challenges = models.TextField("biggest challenge")
    lessons_learned = models.TextField("what you learned")
    image = models.CharField("screenshot static path", max_length=300, blank=True,
        validators=[validate_static_image],
        help_text="Place the file under static/, then enter e.g. images/projects/chatbot.png. Leave blank until available.")
    image_alt = models.CharField(max_length=240, blank=True,
                                help_text="Describe the screenshot for screen-reader users.")
    links = models.JSONField(default=list, blank=True, validators=[validate_links],
                             help_text='Example: [{"label": "GitHub", "url": "https://github.com/your/repo"}]')
    sort_order = models.PositiveIntegerField(default=0)
    featured = models.BooleanField(default=False)
    is_placeholder = models.BooleanField(default=True,
        help_text="Uncheck only after replacing ALL placeholder copy with your verified work.")

    class Meta:
        ordering = ["sort_order", "title"]

    def __str__(self):
        return self.title

    def get_absolute_url(self):
        return reverse("portfolio:project_detail", kwargs={"slug": self.slug})

    @property
    def tool_list(self):
        return [line.strip() for line in self.tools_used.splitlines() if line.strip()]

    @property
    def feature_list(self):
        return [line.strip() for line in self.key_features.splitlines() if line.strip()]


class Skill(models.Model):
    name = models.CharField(max_length=120)
    category = models.CharField(max_length=80)
    description = models.TextField(blank=True)
    sort_order = models.PositiveIntegerField(default=0)
    is_placeholder = models.BooleanField(default=True)

    class Meta:
        ordering = ["sort_order", "name"]

    def __str__(self):
        return self.name


class PortfolioProfile(models.Model):
    display_name = models.CharField(max_length=120)
    headline = models.CharField(max_length=180)
    introduction = models.TextField()
    about = models.TextField()
    learning_focus = models.TextField(blank=True)
    portrait = models.CharField("portrait static path", max_length=300, blank=True,
        validators=[validate_static_image], help_text="Example: images/profile/portrait.jpg (relative to static/).")
    resume_introduction = models.TextField(blank=True)
    resume = models.CharField("resume PDF static path", max_length=300, blank=True,
        validators=[validate_static_pdf], help_text="Example: documents/resume.pdf (relative to static/).")
    contact_introduction = models.TextField(blank=True)
    email = models.EmailField(blank=True)
    github_url = models.URLField(blank=True)
    linkedin_url = models.URLField(blank=True)
    is_placeholder = models.BooleanField(default=True)

    class Meta:
        verbose_name = "portfolio profile"

    def __str__(self):
        return "Portfolio profile"

    def save(self, *args, **kwargs):
        # One profile supplies all personal-content pages.
        self.pk = 1
        return super().save(*args, **kwargs)
