from django.conf import settings
from django.contrib.staticfiles import finders
from pathlib import PurePosixPath

from .models import PortfolioProfile, Project, Skill


def portfolio_profile(request):
    profile = PortfolioProfile.objects.first()
    resume_preview = ""
    if profile and profile.resume and getattr(request.resolver_match, "url_name", "") == "resume":
        candidate = str(PurePosixPath(profile.resume).with_suffix(".png"))
        if finders.find(candidate):
            resume_preview = candidate
    return {
        "profile": profile,
        "resume_preview": resume_preview,
        "admin_enabled": settings.ADMIN_ENABLED,
        "has_placeholders": (
            not profile or profile.is_placeholder
            or Project.objects.filter(is_placeholder=True).exists()
            or Skill.objects.filter(is_placeholder=True).exists()
        ),
    }
