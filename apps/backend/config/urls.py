from core import views as core_views
from departments.marketing.api import urls as marketing_urls
from django.contrib import admin
from django.urls import include, path
from media import views as media_views
from workflows import urls as workflow_urls

api_v1 = [
    path("auth/csrf", core_views.csrf),
    path("auth/login", core_views.login_view),
    path("auth/logout", core_views.logout_view),
    path("auth/me", core_views.me),
    path("media", media_views.media),
    path("marketing/", include(marketing_urls)),
    *workflow_urls.api_urlpatterns,
]

urlpatterns = [
    path("admin/", admin.site.urls),
    path("health", core_views.health),
    path("api/v1/", include(api_v1)),
    path("internal/v1/", include(workflow_urls.internal_urlpatterns)),
]
