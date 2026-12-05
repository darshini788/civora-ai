import uuid
from django.http import HttpResponse
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from .models import CitizenRequest
from .request_generator import build_formal_request


def requests_view(request):
    all_requests = CitizenRequest.objects.order_by("-created_at")
    prefill_scheme = request.GET.get("scheme", "PM YASASVI Post-Matric Scholarship").strip()

    if request.method == "GET" and request.GET.get("download_pk"):
        obj = get_object_or_404(CitizenRequest, pk=request.GET.get("download_pk"))
        packet = (
            "============================================================\n"
            "NAMMANOTICE — OFFICIAL CITIZEN GRIEVANCE & EVIDENCE PACKET\n"
            "============================================================\n"
            f"Tracking ID      : {obj.request_id}\n"
            f"Citizen Name     : {obj.citizen_name}\n"
            f"Notification Mail: {obj.citizen_email}\n"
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

        if action == "draft_request":
            name = request.POST.get("citizen_name", "").strip()
            email = request.POST.get("citizen_email", "citizen@example.com").strip()
            scheme = request.POST.get("scheme_name", prefill_scheme).strip()
            problem = request.POST.get("problem_description", "").strip()

            if len(problem) < 8:
                messages.error(request, "Please describe your issue clearly before generating a draft.")
                return redirect("requests_page")

            draft = build_formal_request(name or "Citizen", scheme, problem)
            obj = CitizenRequest.objects.create(
                request_id=draft["request_id"],
                citizen_name=name or "Citizen",
                citizen_email=email,
                scheme_name=scheme,
                problem_description=problem,
                matched_department=draft["matched_department"],
                channel_info=draft["channel_info"],
                portal_url=draft["portal_url"],
                subject_line=draft["subject_line"],
                generated_letter=draft["generated_letter"],
                status="APPROVAL_PENDING",
            )
            obj.log_event("Draft created. Awaiting citizen approval before opening official portal.")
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
        {"requests": all_requests, "prefill_scheme": prefill_scheme},
    )
