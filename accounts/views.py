from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.models import User
from django.shortcuts import redirect, render
from .models import CitizenProfile


def register_view(request):
    if request.method == "POST":
        username = request.POST.get("username", "").strip()
        password = request.POST.get("password", "")
        full_name = request.POST.get("full_name", "").strip()
        phone = request.POST.get("phone", "").strip()
        address = request.POST.get("address", "").strip()
        role = request.POST.get("role", "Student").strip()
        income_raw = (request.POST.get("family_income") or request.POST.get("annual_income") or "").strip()
        education = request.POST.get("education", "").strip()
        category = request.POST.get("category", "").strip()
        photo = request.FILES.get("photo")

        if not username or not password:
            messages.error(request, "Username and password are required.")
            return render(request, "authentication/register.html")

        if User.objects.filter(username=username).exists():
            messages.error(request, "Username already exists.")
            return render(request, "authentication/register.html")

        user = User.objects.create_user(username=username, password=password)
        profile, _ = CitizenProfile.objects.get_or_create(user=user)
        profile.full_name = full_name
        profile.phone = phone
        profile.address = address
        profile.role = role or "Student"
        profile.family_income = int(float(income_raw)) if income_raw else None
        profile.education = education
        profile.category = category
        if photo:
            profile.photo = photo
        profile.save()

        login(request, user)
        return redirect("/")

    return render(request, "authentication/register.html")
