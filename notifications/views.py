from django.shortcuts import render
from .models import CitizenAlert


def alerts_view(request):
    alerts = CitizenAlert.objects.order_by("-created_at")
    return render(request, "citizen/alerts.html", {"alerts": alerts})
