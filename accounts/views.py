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
    preserve_existing = "full_name" not in request.POST and "email" not in request.POST

    if "full_name" in request.POST:
        profile.full_name = (request.POST.get("full_name") or "").strip()
    elif not profile.full_name and fallback_username:
        profile.full_name = fallback_username

    text_fields = ["email", "phone", "gender", "dob", "address", "state", "district", "pincode", "education", "category"]
    for field in text_fields:
        if field in request.POST:
            setattr(profile, field, (request.POST.get(field) or "").strip())

    if "role" in request.POST:
        profile.role = (request.POST.get("role") or "").strip() or (profile.role or "Student")
    elif not profile.role:
        profile.role = "Student"

    income_raw = (request.POST.get("family_income") or request.POST.get("annual_income") or "").strip()
    if income_raw:
        profile.family_income = int(float(income_raw))
    elif "family_income" in request.POST or "annual_income" in request.POST:
        profile.family_income = None

    all_files = []
    all_labels = []

    named_slots = [
        ("photo", "photo_name", "Applicant Photo"),
        ("signature_photo", "signature_photo_name", "Signature Photo"),
        ("id_document_photo", "id_document_photo_name", "ID / Document Photo"),
        ("fingerprint_scan", "fingerprint_scan_name", "Fingerprint Scan"),
    ]
    for file_key, name_key, default_label in named_slots:
        f = request.FILES.get(file_key)
        if f:
            setattr(profile, file_key, f)
            custom_lbl = (request.POST.get(name_key) or "").strip() or default_label
            CitizenVaultPhoto.objects.create(profile=profile, file=f, label=custom_lbl)
            all_files.append(f)
            all_labels.append(custom_lbl)

    raw_extra = request.FILES.getlist("extra_photos")
    raw_extra_names = request.POST.getlist("extra_photo_names")
    extra_files = raw_extra[:MAX_EXTRA_PHOTOS]
    dropped_count = max(0, len(raw_extra) - MAX_EXTRA_PHOTOS)

    for idx, ef in enumerate(extra_files):
        given_name = (raw_extra_names[idx] if idx < len(raw_extra_names) else "").strip()
        photo_label = given_name or ef.name
        CitizenVaultPhoto.objects.create(profile=profile, file=ef, label=photo_label)
        all_files.append(ef)
        all_labels.append(photo_label)

    extracted = extract_profile_data_from_files(all_files, file_labels=all_labels)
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
    vault_photos = profile.vault_photos.order_by("-uploaded_at")[:MAX_EXTRA_PHOTOS]
    return render(
        request,
        "citizen/profile.html",
        {
            "profile": profile,
            "vault_photos": vault_photos,
            "max_extra_photos": MAX_EXTRA_PHOTOS,
        },
    )


def logout_view(request):
    logout(request)
    return redirect("login")
