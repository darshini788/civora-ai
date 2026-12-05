from django.shortcuts import render, redirect
from django.contrib.auth import login, logout, authenticate
from django.contrib.auth.models import User
from django.contrib import messages
from .models import CitizenProfile


def login_view(request):
    if request.method == "POST":
        username = request.POST.get("username", "").strip()
        password = request.POST.get("password", "")
        user = authenticate(request, username=username, password=password)
        if user:
            login(request, user)
            return redirect("citizen_dashboard")
        messages.error(request, "Invalid username or password.")
    return render(request, "authentication/login.html")


def register_view(request):
    if request.method == "POST":
        username = request.POST.get("username", "").strip()
        password = request.POST.get("password", "").strip()
        role = request.POST.get("role", "Student")
        income = int(request.POST.get("family_income") or 230000)
        education = request.POST.get("education", "Undergraduate").strip()
        category = request.POST.get("category", "OBC").strip()

        if not username or not password:
            messages.error(request, "Username and password are required.")
        elif User.objects.filter(username=username).exists():
            messages.error(request, "Username already exists.")
        else:
            user = User.objects.create_user(username=username, password=password)
            CitizenProfile.objects.create(
                user=user,
                role=role,
                family_income=income,
                education=education,
                category=category,
            )
            login(request, user)
            messages.success(request, "Profile created! Personalized schemes updated.")
            return redirect("citizen_dashboard")
    return render(request, "authentication/register.html")


def profile_view(request):
    if not request.user.is_authenticated:
        return redirect("login")
    profile, _ = CitizenProfile.objects.get_or_create(user=request.user)
    if request.method == "POST":
        profile.role = request.POST.get("role", profile.role)
        profile.family_income = int(request.POST.get("family_income") or profile.family_income)
        profile.education = request.POST.get("education", profile.education).strip()
        profile.category = request.POST.get("category", profile.category).strip()
        profile.save()
        messages.success(request, "Citizen profile updated.")
        return redirect("citizen_dashboard")
    return render(request, "citizen/profile.html", {"profile": profile})


def logout_view(request):
    logout(request)
    return redirect("citizen_dashboard")
