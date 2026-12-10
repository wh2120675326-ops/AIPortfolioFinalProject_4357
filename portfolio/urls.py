from django.urls import path
from . import views, job_search_web, ml_views, job_excel
from . import personal_ai_views

app_name = "portfolio"
urlpatterns = [
    path("api/personal-ai/state/", personal_ai_views.state, name="personal_ai_state"),
    path("api/personal-ai/chat/", personal_ai_views.send, name="personal_ai_chat"),
    path("api/personal-ai/new-chat/", personal_ai_views.new_chat, name="personal_ai_new_chat"),
    path("", views.home, name="home"),
    path("projects/", views.projects, name="projects"),
    path("projects/n8n-agent-workflow/download/", views.acehandyman_download, name="acehandyman_download"),
    path("projects/langchain-agent/excel/export/", job_excel.export, name="job_excel_export"),
    path("projects/langchain-agent/excel/inspect/", job_excel.inspect_workbook, name="job_excel_inspect"),
    path("projects/langchain-agent/excel/append-user/", job_excel.append_user_workbook, name="job_excel_user_append"),
    path("projects/langchain-agent/excel/append/", job_excel.append, name="job_excel_append"),
    path("projects/langchain-agent/api/", job_search_web.api, name="job_search_api"),
    path("projects/machine-learning/predict/", ml_views.predict_api, name="ml_predict"),
    path("projects/machine-learning/sample/", ml_views.sample_api, name="ml_sample"),
    path("projects/machine-learning/original-predictions/", ml_views.original_predictions, name="ml_original_predictions"),
    path("projects/campus-skillswap/", views.legacy_django_project, name="legacy_django_project"),
    path("projects/<slug:slug>/", views.project_detail, name="project_detail"),
    path("about/", views.about, name="about"),
    path("skills/", views.skills, name="skills"),
    path("resume/", views.resume, name="resume"),
    path("contact/", views.contact, name="contact"),
]
