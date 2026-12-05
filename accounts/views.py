from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.shortcuts import redirect, render
from .models import CitizenProfile, CitizenVaultPhoto
from .photo_extractor import extract_profile_data_from_files, fill_missing_fields_from_extracted

MAX_EXTRA_PHOTOS = 15

PROFILE_AUTO_FIELDS = [
    "full_name",
    "email",
    "phone",
    "gender",
    "dob",
    "address",
    "state",
    "district",
    "pincode",
    "role",
    "family_income",
    "education",
    "category",
]


def _save_profile_from_request(profile, request, fallback_username=""):
    typed_name = (request.POST.get("full_name") or "").strip()
    profile.full_name = typed_name
    profile.email = (request.POST.get("email") or "").strip()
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

    all_files = []
    for key in ("photo", "signature_photo", "id_document_photo", "fingerprint_scan"):
        f = request.FILES.get(key)
        if f:
            setattr(profile, key, f)
            all_files.append(f)

    raw_extra = request.FILES.getlist("extra_photos")
    extra_files = raw_extra[:MAX_EXTRA_PHOTOS]
    dropped_count = max(0, len(raw_extra) - MAX_EXTRA_PHOTOS)

    for ef in extra_files:
        CitizenVaultPhoto.objects.create(profile=profile, file=ef, label=ef.name)
        all_files.append(ef)

    extracted = extract_profile_data_from_files(all_files)
    filled_fields = fill_missing_fields_from_extracted(profile, extracted, PROFILE_AUTO_FIELDS)

    if not profile.full_name:
        profile.full_name = fallback_username

    profile.save()
    return filled_fields, len(extra_files), dropped_count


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
        filled_fields, saved_extra, dropped = _save_profile_from_request(profile, request, fallback_username=username)

        if profile.email and not user.email:
            user.email = profile.email
            user.save(update_fields=["email"])

        if dropped:
            messages.warning(
                request,
                f"Maximum {MAX_EXTRA_PHOTOS} additional photos allowed per upload; saved {saved_extra} and skipped {dropped}.",
            )
        if filled_fields:
            messages.info(request, f"Auto-filled from uploaded photos: {', '.join(filled_fields)}.")

        login(request, user)
        return redirect("/")

    return render(request, "authentication/register.html")


@login_required
def profile_view(request):
    profile, _ = CitizenProfile.objects.get_or_create(user=request.user)
    if request.method == "POST":
        filled_fields, saved_extra, dropped = _save_profile_from_request(
            profile, request, fallback_username=request.user.username
        )
        if profile.email and request.user.email != profile.email:
            request.user.email = profile.email
            request.user.save(update_fields=["email"])
        if dropped:
            messages.warning(
                request,
                f"Maximum {MAX_EXTRA_PHOTOS} additional photos allowed per upload; saved {saved_extra} and skipped {dropped}.",
            )
        if filled_fields:
            messages.success(
                request,
                f"Profile & vault updated. Auto-filled missing fields from photos: {', '.join(filled_fields)}.",
            )
        else:
            messages.success(request, "Citizen profile and document/photo vault updated.")
        return redirect("profile")
    return render(request, "citizen/profile.html", {"profile": profile})


def logout_view(request):
    logout(request)
    return redirect("login")
