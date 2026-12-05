from django.urls import path
from . import views

urlpatterns = [
    path("", views.portal_home_view, name="citizen_dashboard"),
    path("portal/<slug:role_slug>/", views.role_portal_view, name="role_portal"),
]
