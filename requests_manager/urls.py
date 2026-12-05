from django.urls import path
from . import views

urlpatterns = [
    path("", views.requests_view, name="requests_page"),
]
