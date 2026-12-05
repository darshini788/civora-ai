from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.shortcuts import redirect, render
from .models import CitizenProfile


def _save_profile_from_request(profile, request, fallback_username=""):
    profile.full_name = (request.POST.get("full_name") or "").strip() or profile.full_name or fallback_username
    profile.email = (request.POST.get("email") or "").strip() or profile.email
    profile.phone = (request.POST.get("phone") or "").strip()
    profile.gender = (request.POST.get("gender") or "").strip()
    profile.dob = (request.POST.get("dob") or "").strip()
    profile.address = (request.POST.get("address") or "").strip()
    profile.state = (request.POST.get("state") or "").strip()
    profile.district = (request.POST.get("district") or "").strip()
    profile.pincode = (request.POST.get("pincode") or "").strip()
    profile.role = (request.POST.get("role") or "").strip() or "Student"

    income_raw = (request.POST.get("family_income") or request.POST.get("annual_income") or "").strip()
    if income_raw:
        profile.family_income = int(float(income_raw))

    profile.education = (request.POST.get("education") or "").strip()
    profile.category = (request.POST.get("category") or "").strip()

    if request.FILES.get("photo"):
        profile.photo = request.FILES["photo"]
    if request.FILES.get("signature_photo"):
        profile.signature_photo = request.FILES["signature_photo"]
    if request.FILES.get("id_document_photo"):
        profile.id_document_photo = request.FILES["id_document_photo"]
    if request.FILES.get("fingerprint_scan"):
        profile.fingerprint_scan = request.FILES["fingerprint_scan"]

    profile.save()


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
        email = request.POST.get("email", "").strip()

        if not username or not password:
            messages.error(request, "Username and password are required.")
            return render(request, "authentication/register.html")

        if User.objects.filter(username=username).exists():
            messages.error(request, "Username already exists.")
            return render(request, "authentication/register.html")

        user = User.objects.create_user(username=username, email=email, password=password)
        profile, _ = CitizenProfile.objects.get_or_create(user=user)
        _save_profile_from_request(profile, request, fallback_username=username)

        login(request, user)
        return redirect("/")

    return render(request, "authentication/register.html")


@login_required
def profile_view(request):
    profile, _ = CitizenProfile.objects.get_or_create(user=request.user)
    if request.method == "POST":
        _save_profile_from_request(profile, request, fallback_username=request.user.username)
        if profile.email and request.user.email != profile.email:
            request.user.email = profile.email
            request.user.save(update_fields=["email"])
        messages.success(request, "Citizen profile and document/photo vault updated.")
        return redirect("profile")
    return render(request, "citizen/profile.html", {"profile": profile})


def logout_view(request):
    logout(request)
    return redirect("login")
