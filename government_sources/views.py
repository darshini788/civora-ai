import hashlib
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from .models import GovernmentSource, WebsiteSnapshot, DemoGovNotice
from .scraper import fetch_and_extract, normalize_text
from monitoring.change_detector import detect_text_diff
from monitoring.comparison import classify_and_explain_change
from notifications.models import CitizenAlert


def _is_admin_user(user):
    return bool(user and user.is_authenticated and (user.is_staff or user.is_superuser))


def admin_login_view(request):
    if _is_admin_user(request.user):
        return redirect("admin_monitor")

    if request.method == "POST":
        username = request.POST.get("username", "").strip()
        password = request.POST.get("password", "")
        user = authenticate(request, username=username, password=password)
        if user is not None and (user.is_staff or user.is_superuser):
            login(request, user)
            messages.success(request, f"Authenticated as Admin ({user.username}).")
            return redirect("admin_monitor")
        messages.error(request, "Access denied. Enter a valid Admin username and password.")

    return render(request, "admin/admin_login.html")


def admin_logout_view(request):
    logout(request)
    messages.info(request, "Signed out of Admin Website Monitor.")
    return redirect("admin_login")


def admin_monitor_view(request):
    if not _is_admin_user(request.user):
        return redirect("admin_login")

    sources = GovernmentSource.objects.all().order_by("-id")
    demo_notice, _ = DemoGovNotice.objects.get_or_create(pk=1)

    if request.method == "POST":
        action = request.POST.get("action")

        if action == "add_source":
            name = request.POST.get("name", "").strip()
            url = request.POST.get("url", "").strip()
            dept = request.POST.get("department", "Official Government Department").strip()
            target = request.POST.get("target_group", "Student").strip()
            if name and url:
                src = GovernmentSource.objects.create(
                    name=name, url=url, department=dept, target_group=target
                )
                try:
                    _, extracted = fetch_and_extract(url)
                    h = hashlib.sha256(normalize_text(extracted).lower().encode()).hexdigest()
                    WebsiteSnapshot.objects.create(
                        source=src,
                        extracted_text=extracted,
                        content_hash=h,
                        change_classification="Baseline Captured",
                        ai_explanation="Initial official content extracted and stored in SQLite.",
                        is_published=True,
                    )
                    messages.success(request, f"Registered & scanned live URL for '{name}'.")
                except Exception as exc:
                    messages.warning(request, f"Registered '{name}', live fetch note: {exc}")
            return redirect("admin_monitor")

        elif action == "rescan_source":
            src = get_object_or_404(GovernmentSource, pk=request.POST.get("source_id"))
            prev = src.snapshots.first()
            try:
                _, new_text = fetch_and_extract(src.url)
                old_text = prev.extracted_text if prev else ""
                changed, new_hash, diff_text = detect_text_diff(old_text, new_text)
                if not changed:
                    messages.info(request, f"No meaningful change detected on '{src.name}'.")
                else:
                    classification, explanation = classify_and_explain_change(
                        src.name, old_text, new_text, diff_text
                    )
                    WebsiteSnapshot.objects.create(
                        source=src,
                        extracted_text=new_text,
                        content_hash=new_hash,
                        diff_summary=diff_text,
                        change_classification=classification,
                        ai_explanation=explanation,
                        is_published=True,
                    )
                    CitizenAlert.objects.create(
                        title=f"{classification}: {src.name}",
                        message=explanation,
                        target_group=src.target_group,
                        source_url=src.url,
                    )
                    messages.success(request, f"Change detected on '{src.name}' -> {classification}!")
            except Exception as exc:
                messages.error(request, f"Scan failed for '{src.name}': {exc}")
            return redirect("admin_monitor")

        elif action == "delete_source":
            src = get_object_or_404(GovernmentSource, pk=request.POST.get("source_id"))
            name = src.name
            src.delete()
            messages.success(request, f"Deleted monitored website '{name}' and its snapshots.")
            return redirect("admin_monitor")

        elif action == "clear_all_sources":
            cnt, _ = GovernmentSource.objects.all().delete()
            messages.success(request, f"Removed {cnt} monitored website record(s).")
            return redirect("admin_monitor")

        elif action == "update_demo_portal":
            demo_notice.scheme_title = request.POST.get("scheme_title", demo_notice.scheme_title).strip()
            demo_notice.income_limit = int(request.POST.get("income_limit") or demo_notice.income_limit)
            demo_notice.deadline_text = request.POST.get("deadline_text", demo_notice.deadline_text).strip()
            demo_notice.required_documents = int(request.POST.get("required_documents") or demo_notice.required_documents)
            demo_notice.save()
            messages.success(request, "Test notice updated. Click 'Re-Scan Now' on a monitored source to compare.")
            return redirect("admin_monitor")

    return render(
        request,
        "admin/monitor.html",
        {"sources": sources, "demo_notice": demo_notice},
    )


def demo_gov_portal_view(request):
    notice, _ = DemoGovNotice.objects.get_or_create(pk=1)
    return render(request, "admin/demo_gov_portal.html", {"notice": notice})
