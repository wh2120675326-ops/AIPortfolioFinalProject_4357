from itertools import groupby

from django.conf import settings
from django.http import FileResponse

from django.shortcuts import get_object_or_404, redirect, render

from .models import Project, Skill
from .acehandyman_demo import DEMO_EMAILS, DEMO_RECORDS


def home(request):
    return render(request, "portfolio/home.html", {
        "featured_projects": Project.objects.filter(featured=True),
        "project_count": Project.objects.count(),
    })


def projects(request):
    category = request.GET.get("category", "")
    categories = Project.objects.order_by("category").values_list("category", flat=True).distinct()
    project_list = Project.objects.all()
    if category:
        project_list = project_list.filter(category=category)
    return render(request, "portfolio/projects.html", {
        "projects": project_list, "categories": categories, "selected_category": category,
    })


def project_detail(request, slug):
    project = get_object_or_404(Project, slug=slug)
    collection = list(Project.objects.all())
    index = collection.index(project)
    extra = {}
    if slug == 'machine-learning':
        from .ml_views import page_context
        extra = page_context()
    elif slug == 'google-ai-studio-media':
        from .aistudio_content import page_context
        extra = page_context()
    elif slug == 'pickleball-league':
        from .courtly_content import page_context
        extra = page_context()
    return render(request, "portfolio/project_detail.html", {
        **extra,
        "project": project,
        "demo_screenshots_available": slug == "n8n-agent-workflow",
        "demo_emails": DEMO_EMAILS if slug == "n8n-agent-workflow" else [],
        "demo_records": DEMO_RECORDS if slug == "n8n-agent-workflow" else [],
        "next_project": collection[index + 1] if index + 1 < len(collection) else None,
        "previous_project": collection[index - 1] if index > 0 else None,
    })


def about(request):
    return render(request, "portfolio/about.html")


def legacy_django_project(request):
    return redirect("portfolio:project_detail", slug="pickleball-league", permanent=True)


def skills(request):
    skill_list = Skill.objects.order_by("category", "sort_order", "name")
    groups = [(category, list(items)) for category, items in groupby(skill_list, key=lambda skill: skill.category)]
    return render(request, "portfolio/skills.html", {"skill_groups": groups})


def resume(request):
    return render(request, "portfolio/resume.html")


def contact(request):
    return render(request, "portfolio/contact.html")




def acehandyman_download(request):
    path = settings.BASE_DIR / "static" / "downloads" / "acehandyman-sanitized.json"
    return FileResponse(path.open("rb"), as_attachment=True,
                        filename="acehandyman-sanitized.json", content_type="application/json")
