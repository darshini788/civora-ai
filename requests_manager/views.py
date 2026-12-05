import uuid
from django.contrib import messages
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from accounts.models import CitizenProfile, CitizenVaultPhoto
from accounts.photo_extractor import extract_profile_data_from_files, fill_missing_fields_from_extracted
from .models import CitizenRequest
from .request_generator import build_formal_request

MAX_EXTRA_PHOTOS = 15

REQUEST_AUTO_FIELDS = [
    "citizen_name",
    "citizen_email",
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


def _get_user_profile(user):
    if user.is_authenticated:
        profile, _ = CitizenProfile.objects.get_or_create(user=user)
        return profile
    return None


def _attach_or_fetch(obj, profile, request, req_field, target_field, profile_field):
    uploaded = request.FILES.get(req_field)
    if uploaded:
        setattr(obj, target_field, uploaded)
        if profile and not getattr(profile, profile_field):
            setattr(profile, profile_field, uploaded)
            profile.save(update_fields=[profile_field])
        return "new upload"
    if profile and getattr(profile, profile_field):
        setattr(obj, target_field, getattr(profile, profile_field).name)
        return "auto-fetched from profile"
    return "not provided"


def requests_view(request):
    all_requests = CitizenRequest.objects.order_by("-created_at")
    prefill_scheme = request.GET.get("scheme", "PM YASASVI Post-Matric Scholarship").strip()
    profile = _get_user_profile(request.user)

    if request.method == "GET" and request.GET.get("download_pk"):
        obj = get_object_or_404(CitizenRequest, pk=request.GET.get("download_pk"))
        packet = (
            "============================================================\n"
            "CIVORA AI — OFFICIAL CITIZEN APPLICATION & GRIEVANCE PACKET\n"
            "============================================================\n"
            f"Tracking ID      : {obj.request_id}\n"
            f"Citizen Name     : {obj.citizen_name}\n"
            f"Notification Mail: {obj.citizen_email}\n"
            f"Phone            : {obj.phone or 'N/A'}\n"
            f"Gender / DOB     : {obj.gender or 'N/A'} / {obj.dob or 'N/A'}\n"
            f"Address          : {obj.address or 'N/A'}\n"
            f"Location         : {obj.district or 'N/A'}, {obj.state or 'N/A'} - {obj.pincode or 'N/A'}\n"
            f"Role / Interest  : {obj.role or 'N/A'}\n"
            f"Family Income (₹): {obj.family_income if obj.family_income is not None else 'N/A'}\n"
            f"Education        : {obj.education or 'N/A'}\n"
            f"Category         : {obj.category or 'N/A'}\n"
            f"Applicant Photo  : {'Attached' if obj.applicant_photo else 'None'}\n"
            f"Signature Photo  : {'Attached' if obj.signature_photo else 'None'}\n"
            f"Document Image   : {'Attached' if obj.id_document_photo else 'None'}\n"
            f"Fingerprint Scan : {'Attached' if obj.fingerprint_scan else 'None'}\n"
            f"Scheme / Service : {obj.scheme_name}\n"
            f"Target Authority : {obj.matched_department}\n"
            f"Official Portal  : {obj.portal_url}\n"
            f"Current Status   : {obj.get_status_display()}\n"
            f"Reference Code   : {obj.receipt_code or 'Pending Official Portal Submission'}\n"
            "------------------------------------------------------------\n"
            f"SUBJECT: {obj.subject_line}\n"
            "------------------------------------------------------------\n\n"
            f"{obj.generated_letter}\n\n"
            "------------------------------------------------------------\n"
            "VERIFIED AUDIT LOG:\n"
            f"{obj.audit_trail}\n"
            "============================================================\n"
        )
        resp = HttpResponse(packet, content_type="text/plain; charset=utf-8")
        resp["Content-Disposition"] = f'attachment; filename="{obj.request_id}_Grievance_Packet.txt"'
        return resp

    if request.method == "POST":
        action = request.POST.get("action")

        if action in {"draft_request", "direct_submit"}:
            default_name = (profile.full_name if profile and profile.full_name else "") or (
                request.user.username if request.user.is_authenticated else "Citizen"
            )
            default_email = (
                (profile.email if profile and profile.email else "")
                or (request.user.email if request.user.is_authenticated and request.user.email else "")
                or "citizen@example.com"
            )

            name = (request.POST.get("citizen_name") or "").strip() or default_name
            email = (request.POST.get("citizen_email") or "").strip() or default_email
            scheme = (request.POST.get("scheme_name") or "").strip() or prefill_scheme

            phone = (request.POST.get("phone") or "").strip() or (profile.phone if profile else "")
            gender = (request.POST.get("gender") or "").strip() or (profile.gender if profile else "")
            dob = (request.POST.get("dob") or "").strip() or (profile.dob if profile else "")
            address = (request.POST.get("address") or "").strip() or (profile.address if profile else "")
            state = (request.POST.get("state") or "").strip() or (profile.state if profile else "")
            district = (request.POST.get("district") or "").strip() or (profile.district if profile else "")
            pincode = (request.POST.get("pincode") or "").strip() or (profile.pincode if profile else "")
            role = (request.POST.get("role") or "").strip() or (profile.role if profile else "Student")

            income_raw = (request.POST.get("family_income") or "").strip()
            family_income = (
                int(float(income_raw))
                if income_raw
                else (profile.family_income if profile else None)
            )
            education = (request.POST.get("education") or "").strip() or (profile.education if profile else "")
            category = (request.POST.get("category") or "").strip() or (profile.category if profile else "")

            problem = (request.POST.get("problem_description") or "").strip()
            if not problem:
                problem = (
                    f"Direct application submission for {scheme} using stored citizen profile vault "
                    f"(Name: {name}, Role: {role or 'Citizen'}, Category: {category or 'General'}, "
                    f"Education: {education or 'N/A'}, Family Income: {family_income or 'N/A'}, "
                    f"Address: {address or 'N/A'})."
                )

            draft = build_formal_request(name, scheme, problem)
            is_direct = action == "direct_submit"
            receipt = f"APP-{uuid.uuid4().hex[:8].upper()}" if is_direct else ""

            obj = CitizenRequest.objects.create(
                user=request.user if request.user.is_authenticated else None,
                request_id=draft["request_id"],
                citizen_name=name,
                citizen_email=email,
                phone=phone,
                gender=gender,
                dob=dob,
                address=address,
                state=state,
                district=district,
                pincode=pincode,
                role=role,
                family_income=family_income,
                education=education,
                category=category,
                scheme_name=scheme,
                problem_description=problem,
                matched_department=draft["matched_department"],
                channel_info=draft["channel_info"],
                portal_url=draft["portal_url"],
                subject_line=draft["subject_line"],
                generated_letter=draft["generated_letter"],
                status="SUBMITTED" if is_direct else "APPROVAL_PENDING",
                receipt_code=receipt,
            )

            photo_src = _attach_or_fetch(obj, profile, request, "photo", "applicant_photo", "photo")
            sig_src = _attach_or_fetch(obj, profile, request, "signature_photo", "signature_photo", "signature_photo")
            doc_src = _attach_or_fetch(obj, profile, request, "id_document_photo", "id_document_photo", "id_document_photo")
            fp_src = _attach_or_fetch(obj, profile, request, "fingerprint_scan", "fingerprint_scan", "fingerprint_scan")

            raw_extra = request.FILES.getlist("extra_photos")
            raw_extra_names = request.POST.getlist("extra_photo_names")
            extra_files = raw_extra[:MAX_EXTRA_PHOTOS]
            dropped_count = max(0, len(raw_extra) - MAX_EXTRA_PHOTOS)

            uploaded_collection = []
            uploaded_labels = []
            for file_key, name_key, default_lbl in (
                ("photo", "photo_name", "Applicant Photo"),
                ("signature_photo", "signature_photo_name", "Signature Photo"),
                ("id_document_photo", "id_document_photo_name", "ID / Document Photo"),
                ("fingerprint_scan", "fingerprint_scan_name", "Fingerprint Scan"),
            ):
                f = request.FILES.get(file_key)
                if f:
                    lbl = (request.POST.get(name_key) or "").strip() or default_lbl
                    uploaded_collection.append(f)
                    uploaded_labels.append(lbl)
                    if profile:
                        CitizenVaultPhoto.objects.create(profile=profile, file=f, label=lbl)

            for idx, ef in enumerate(extra_files):
                given_name = (raw_extra_names[idx] if idx < len(raw_extra_names) else "").strip()
                lbl = given_name or ef.name
                uploaded_collection.append(ef)
                uploaded_labels.append(lbl)
                if profile:
                    CitizenVaultPhoto.objects.create(profile=profile, file=ef, label=lbl)

            extracted = extract_profile_data_from_files(uploaded_collection, file_labels=uploaded_labels)
            if extracted:
                mapped_extracted = dict(extracted)
                if not mapped_extracted.get("citizen_name") and mapped_extracted.get("full_name"):
                    mapped_extracted["citizen_name"] = mapped_extracted["full_name"]
                if not mapped_extracted.get("citizen_email") and mapped_extracted.get("email"):
                    mapped_extracted["citizen_email"] = mapped_extracted["email"]
                fill_missing_fields_from_extracted(obj, mapped_extracted, REQUEST_AUTO_FIELDS)
                if profile:
                    fill_missing_fields_from_extracted(
                        profile,
                        extracted,
                        [f for f in REQUEST_AUTO_FIELDS if f not in {"citizen_name", "citizen_email"}],
                    )
                    if not profile.full_name and obj.citizen_name:
                        profile.full_name = obj.citizen_name
                    profile.save()

            obj.save()

            if dropped_count:
                messages.warning(
                    request,
                    f"Maximum {MAX_EXTRA_PHOTOS} additional photos allowed per upload; used {len(extra_files)} and skipped {dropped_count}.",
                )

            vault_summary = (
                f"Photo: {photo_src}, Signature: {sig_src}, "
                f"Document: {doc_src}, Fingerprint: {fp_src}, Extra Photos: {len(extra_files)}/{MAX_EXTRA_PHOTOS}"
            )
            if is_direct:
                obj.log_event(
                    f"Application submitted directly in app using stored CitizenProfile data ({vault_summary}). Receipt: {receipt}"
                )
                obj.save()
                messages.success(request, f"Application {obj.request_id} submitted with stored profile & vault files (Ref: {receipt}).")
            else:
                obj.log_event(f"Draft created with profile data ({vault_summary}).")
                obj.save()
                messages.success(request, f"Draft {obj.request_id} created with auto-fetched profile data.")
            return redirect("requests_page")

        elif action == "update_state":
            obj = get_object_or_404(CitizenRequest, pk=request.POST.get("pk"))
            target = request.POST.get("target_status")
            ext_ref = request.POST.get("external_ref", "").strip()
            valid_transitions = {
                "APPROVAL_PENDING": {"APPROVED", "DECLINED"},
                "APPROVED": {"SUBMITTED"},
                "SUBMITTED": {"ACKNOWLEDGED"},
                "ACKNOWLEDGED": {"UNDER_REVIEW", "RESOLVED"},
                "UNDER_REVIEW": {"RESOLVED"},
            }
            if target in valid_transitions.get(obj.status, set()):
                obj.status = target
                if target == "SUBMITTED":
                    obj.receipt_code = ext_ref or f"USER-CONF-{uuid.uuid4().hex[:6].upper()}"
                    obj.log_event(
                        f"User confirmed submission on official portal ({obj.portal_url}). Logged Reference: {obj.receipt_code}"
                    )
                else:
                    obj.log_event(f"Status updated to: {obj.get_status_display()}")
                obj.save()
                messages.success(request, f"{obj.request_id} -> {obj.get_status_display()}.")
            return redirect("requests_page")

        elif action == "delete_request":
            obj = get_object_or_404(CitizenRequest, pk=request.POST.get("pk"))
            rid = obj.request_id
            obj.delete()
            messages.success(request, f"Deleted request {rid}.")
            return redirect("requests_page")

    return render(
        request,
        "citizen/requests.html",
        {
            "requests": all_requests,
            "prefill_scheme": prefill_scheme,
            "profile": profile,
        },
    )
