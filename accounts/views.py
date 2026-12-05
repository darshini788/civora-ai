from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.shortcuts import redirect, render
from .models import CitizenProfile


def login_view(request):
    if request.method == "POST":
        username = request.POST.get("username", "").strip()
        password = request.POST.get("password", "")
        user = authenticate(request, username=username, password=password)
        if user is not None:
            login(request, user)
            return redirect("/")
        messages.error(request, "Invalid username or password.")
    return render(request, "authentication/login.html")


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
        profile.full_name = full_name or username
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


@login_required
def profile_view(request):
    profile, _ = CitizenProfile.objects.get_or_create(user=request.user)
    if request.method == "POST":
        profile.full_name = request.POST.get("full_name", "").strip()
        profile.phone = request.POST.get("phone", "").strip()
        profile.address = request.POST.get("address", "").strip()
        profile.role = request.POST.get("role", profile.role or "Student").strip()
        income_raw = (request.POST.get("family_income") or request.POST.get("annual_income") or "").strip()
        profile.family_income = int(float(income_raw)) if income_raw else None
        profile.education = request.POST.get("education", "").strip()
        profile.category = request.POST.get("category", "").strip()
        if request.FILES.get("photo"):
            profile.photo = request.FILES["photo"]
        profile.save()
        messages.success(request, "Citizen profile updated.")
        return redirect("profile")
    return render(request, "citizen/profile.html", {"profile": profile})


def logout_view(request):
    logout(request)
    return redirect("login")
