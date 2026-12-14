from django.urls import path

from . import views

api_urlpatterns = [
    path("gates", views.gates),
    path("tasks", views.tasks),
]
internal_urlpatterns = [
    path("tasks/<uuid:task_id>/events", views.task_event),
]
