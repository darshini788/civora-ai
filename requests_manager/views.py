import uuid
from django.contrib import messages
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from accounts.models import CitizenProfile
from .models import CitizenRequest
from .request_generator import build_formal_request


def _get_user_profile(user):
    if user.is_authenticated:
        profile, _ = CitizenProfile.objects.get_or_create(user=user)
        return profile
    return None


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
            f"Address          : {obj.address or 'N/A'}\n"
            f"Role / Interest  : {obj.role or 'N/A'}\n"
            f"Family Income (₹): {obj.family_income if obj.family_income is not None else 'N/A'}\n"
            f"Education        : {obj.education or 'N/A'}\n"
            f"Category         : {obj.category or 'N/A'}\n"
            f"Photo Attached   : {'Yes' if obj.applicant_photo else 'No'}\n"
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
                request.user.email
                if request.user.is_authenticated and request.user.email
                else "citizen@example.com"
            )
            name = (request.POST.get("citizen_name") or "").strip() or default_name
            email = (request.POST.get("citizen_email") or "").strip() or default_email
            scheme = (request.POST.get("scheme_name") or "").strip() or prefill_scheme

            phone = (request.POST.get("phone") or "").strip() or (profile.phone if profile else "")
            address = (request.POST.get("address") or "").strip() or (profile.address if profile else "")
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
                    f"Direct application submission for {scheme} using stored citizen profile "
                    f"(Name: {name}, Role: {role or 'Citizen'}, Category: {category or 'General'}, "
                    f"Education: {education or 'N/A'}, Family Income: {family_income or 'N/A'})."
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
                address=address,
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

            uploaded_photo = request.FILES.get("photo")
            if uploaded_photo:
                obj.applicant_photo = uploaded_photo
            elif profile and profile.photo:
                obj.applicant_photo.name = profile.photo.name

            if is_direct:
                obj.log_event(
                    f"Application submitted directly in app using stored CitizenProfile data. Receipt: {receipt}"
                )
                obj.save()
                messages.success(request, f"Application {obj.request_id} submitted with stored profile details (Ref: {receipt}).")
            else:
                obj.log_event("Draft created with profile data. Awaiting citizen approval before official portal handoff.")
                obj.save()
                messages.success(request, f"Draft {obj.request_id} created. Approve it to open the official portal.")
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
