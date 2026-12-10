from django.contrib import admin
from .models import PortfolioProfile, Project, Skill

admin.site.site_header = "AI Portfolio Administration"
admin.site.site_title = "Portfolio admin"
admin.site.index_title = "Manage your portfolio content"


@admin.register(Project)
class ProjectAdmin(admin.ModelAdmin):
    list_display = ["title", "category", "featured", "is_placeholder", "sort_order"]
    list_filter = ["category", "featured", "is_placeholder"]
    search_fields = ["title", "summary", "tools_used"]
    prepopulated_fields = {"slug": ("title",)}
    list_editable = ["featured", "sort_order"]
    fieldsets = [
        ("Overview", {"fields": ["title", "slug", "summary", "description", "category"]}),
        ("Project story", {"fields": ["business_problem", "tools_used", "key_features", "role", "challenges", "lessons_learned"]}),
        ("Visual & links", {"fields": ["image", "image_alt", "links"]}),
        ("Display", {"fields": ["featured", "sort_order", "is_placeholder"]}),
    ]


@admin.register(Skill)
class SkillAdmin(admin.ModelAdmin):
    list_display = ["name", "category", "is_placeholder", "sort_order"]
    list_filter = ["category", "is_placeholder"]
    search_fields = ["name", "description"]


@admin.register(PortfolioProfile)
class PortfolioProfileAdmin(admin.ModelAdmin):
    fieldsets = [
        ("Home", {"fields": ["display_name", "headline", "introduction", "is_placeholder"]}),
        ("About", {"fields": ["about", "learning_focus", "portrait"]}),
        ("Resume", {"fields": ["resume_introduction", "resume"]}),
        ("Contact", {"fields": ["contact_introduction", "email", "github_url", "linkedin_url"]}),
    ]

    def has_add_permission(self, request):
        return not PortfolioProfile.objects.exists() and super().has_add_permission(request)

    def has_delete_permission(self, request, obj=None):
        return False
