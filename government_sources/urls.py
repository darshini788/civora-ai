from django.urls import path
from . import views

urlpatterns = [
    path("", views.admin_monitor_view, name="admin_monitor"),
    path("login/", views.admin_login_view, name="admin_login"),
    path("logout/", views.admin_logout_view, name="admin_logout"),
    path("demo-gov-portal/", views.demo_gov_portal_view, name="demo_gov_portal"),
]
