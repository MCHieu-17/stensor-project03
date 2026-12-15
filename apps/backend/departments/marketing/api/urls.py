from django.urls import path

from . import views

urlpatterns = [
    path("projects", views.project_list),
    path("projects/<str:project_id>", views.project_detail),
    path("projects/<str:project_id>/research", views.project_research),
    path("projects/<str:project_id>/plan", views.project_plan),
    path("projects/<str:project_id>/select", views.project_select),
    path("projects/<str:project_id>/posts/<str:post_id>/review", views.post_review),
    path("projects/<str:project_id>/posts/<str:post_id>/retry", views.post_retry),
    path("projects/<str:project_id>/posts/<str:post_id>/cancel", views.post_cancel),
    path("voices", views.voice_catalog),
    path("voices/select", views.voice_select),
    path("voices/preview", views.voice_preview),
    path("formats", views.format_overview),
    path("formats/versions", views.format_versions),
    path("formats/versions/<str:version_id>", views.format_version_detail),
    path("formats/samples", views.sample_list),
    path("formats/samples/scan", views.sample_scan),
    path("formats/samples/<str:sample_id>", views.sample_detail),
    path("formats/samples/<str:sample_id>/retry", views.sample_retry),
    path("formats/samples/<str:sample_id>/frames/<int:index>", views.sample_frame),
    path("formats/drafts", views.draft_list),
    path("formats/drafts/from-feedback", views.draft_from_feedback),
    path("formats/drafts/<str:draft_id>", views.draft_detail),
    path("formats/drafts/<str:draft_id>/publish", views.draft_publish),
]
