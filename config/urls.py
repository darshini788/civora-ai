from django.views.generic import RedirectView
from django.contrib import admin
from django.urls import path, include

urlpatterns = [
    path("alerts/", RedirectView.as_view(url="/notifications/", permanent=False)),
    path("django-admin/", admin.site.urls),
    path("", include("schemes.urls")),
    path("accounts/", include("accounts.urls")),
    path("admin-monitor/", include("government_sources.urls")),
    path("assistant/", include("ai_assistant.urls")),
    path("requests/", include("requests_manager.urls")),
    path("notifications/", include("notifications.urls")),
]
