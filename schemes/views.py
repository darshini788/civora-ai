from django.shortcuts import render
from government_sources.models import GovernmentSource, WebsiteSnapshot
import re
from .models import Scheme
from .eligibility import check_eligibility
from government_sources.models import GovernmentSource
from notifications.models import CitizenAlert
from requests_manager.models import CitizenRequest

PORTAL_META = {
    "student": {"slug": "student", "title": "Student Portal", "target_group": "Student", "badge": "Scholarships & Education", "icon": "🎓", "tagline": "Student schemes, rule updates, eligibility checks, and request tracking."},
    "farmer": {"slug": "farmer", "title": "Farmer Portal", "target_group": "Farmer", "badge": "Agriculture & Subsidies", "icon": "🌾", "tagline": "Farmer schemes, agricultural updates, eligibility checks, and request tracking."},
    "pensioner": {"slug": "pensioner", "title": "Pensioner Portal", "target_group": "Pensioner", "badge": "Senior Citizens & Pensions", "icon": "🧓", "tagline": "Pension updates, eligibility checks, and citizen request tracking."},
    "msme": {"slug": "msme", "title": "Small Business (MSME) Portal", "target_group": "MSME", "badge": "Enterprise & Credit", "icon": "🏪", "tagline": "MSME schemes, rule changes, eligibility checks, and request tracking."},
    "general": {"slug": "general", "title": "General Citizen Portal", "target_group": "General", "badge": "Public Services & Rights", "icon": "🏛️", "tagline": "General citizen schemes, notifications, eligibility checks, and request tracking."},
}




def _get_default_portal_info(role):
    from government_sources.models import GovernmentSource
    from schemes.models import Scheme
    
    # 1. Try to find a specific Scheme first
    if role == 'farmer':
        scheme = Scheme.objects.filter(title__icontains='kisan').first()
        source = GovernmentSource.objects.filter(name__icontains='kisan').first()
    elif role == 'student':
        scheme = Scheme.objects.filter(title__icontains='yasasvi').first() or Scheme.objects.filter(title__icontains='scholarship').first()
        source = GovernmentSource.objects.filter(name__icontains='yasasvi').first() or GovernmentSource.objects.filter(name__icontains='scholarship').first()
    else:
        scheme = Scheme.objects.first()
        source = GovernmentSource.objects.first()

    if scheme:
        return {
            "title": scheme.title,
            "description": scheme.description,
            "income": f"₹{scheme.max_income}" if scheme.max_income else "Not specified",
            "education": scheme.allowed_education,
            "department": scheme.department,
            "url": scheme.official_url,
        }
    elif source:
        # Fallback to GovernmentSource if no Scheme object exists
        return {
            "title": source.name,
            "description": f"Monitored official portal for {source.target_group}. Scanned from {source.url}.",
            "income": "Refer to official portal",
            "education": "Refer to official portal",
            "department": source.department,
            "url": source.url,
        }
    else:
        return {
            "title": "No Data Indexed Yet",
            "description": "Please go to Admin Website Monitor and scan a website.",
            "income": "N/A",
            "education": "N/A",
            "department": "N/A",
            "url": "#",
        }

def _extract_portal_text(portal_type):
    try:
        if portal_type == 'farmer':
            source = GovernmentSource.objects.filter(name__icontains='kisan').first()
        elif portal_type == 'student':
            source = GovernmentSource.objects.filter(name__icontains='yasasvi').first() or GovernmentSource.objects.filter(name__icontains='scholarship').first()
        else:
            source = GovernmentSource.objects.first()

        if not source:
            return None, "No source found.", "No source found."

        snap = WebsiteSnapshot.objects.filter(source=source).order_by('-captured_at').first()
        
        if not snap or not snap.extracted_text:
            return source, "No snapshot data yet. Please go to Admin Website Monitor and click Scan.", "No snapshot data yet."

        text = re.sub(r'\s+', ' ', snap.extracted_text)
        sentences = re.split(r'(?<=[.!?])\s+', text)
        
        elig = [s for s in sentences if any(w in s.lower() for w in ['eligib', 'income', 'document', 'certificate', 'category'])]
        proc = [s for s in sentences if any(w in s.lower() for w in ['apply', 'procedure', 'step', 'register'])]

        elig_text = " ".join(elig[:3]) if elig else "No specific eligibility sentences found in the raw text."
        proc_text = " ".join(proc[:3]) if proc else "No specific procedure sentences found in the raw text."
        
        return source, elig_text, proc_text
    except Exception as e:
        return None, f"Error: {str(e)}", f"Error: {str(e)}"

def portal_home_view(request):
    if not request.user.is_authenticated and request.GET.get("start") != "1":
        return render(
            request,
            "citizen/welcome.html",
            {
                "monitored_count": GovernmentSource.objects.count(),
                "alert_count": CitizenAlert.objects.count(),
            },
        )
    portals = list(PORTAL_META.values())
    return render(
        request,
        "citizen/portal_selector.html",
        {
            "portals": portals,
            "monitored_count": GovernmentSource.objects.count(),
            "alert_count": CitizenAlert.objects.count(),
            "request_count": CitizenRequest.objects.count(),
        },
    )


DOMAIN_APPLICATION_PATHS = {
    "ssp.karnataka.gov.in": "https://ssp.postmatric.karnataka.gov.in/",
    "ssp.postmatric.karnataka.gov.in": "https://ssp.postmatric.karnataka.gov.in/",
    "scholarships.gov.in": "https://scholarships.gov.in/ApplicationForm/",
    "pmkisan.gov.in": "https://pmkisan.gov.in/RegistrationFormNew.aspx",
    "udyamregistration.gov.in": "https://udyamregistration.gov.in/Government-India/Ministry-MSME-registration.htm",
    "nsap.nic.in": "https://nsap.nic.in/",
}


def resolve_direct_application_url(raw_url: str, fallback_slug: str = "general") -> str:
    url = (raw_url or "").strip()
    if not url or url == "#":
        defaults = {
            "student": "https://scholarships.gov.in/ApplicationForm/",
            "farmer": "https://pmkisan.gov.in/RegistrationFormNew.aspx",
            "pensioner": "https://nsap.nic.in/",
            "msme": "https://udyamregistration.gov.in/Government-India/Ministry-MSME-registration.htm",
        }
        return defaults.get((fallback_slug or "general").lower(), "https://services.india.gov.in/")

    # Strip trailing slash and protocol to check if user only saved the root domain
    cleaned = url.rstrip("/")
    without_proto = cleaned.split("://", 1)[-1].lower()
    if "/" not in without_proto:
        # Root domain only (e.g., https://ssp.karnataka.gov.in or https://scholarships.gov.in)
        for domain, direct_form_url in DOMAIN_APPLICATION_PATHS.items():
            if without_proto == domain or without_proto.endswith("." + domain):
                return direct_form_url
    return url


def _clean_diff_snippet(raw_text: str, max_len: int = 240) -> str:
    if not raw_text:
        return ""
    text = str(raw_text)
    text = re.sub(r"@@[^@]+@@", " ", text)
    text = re.sub(r"(?m)^(?:---|\+\+\+).*$", " ", text)
    if text.count(" +") >= 4:
        text = text.replace(" +", " ").replace("+", " ")
    text = re.sub(r"\s+", " ", text).strip(" ;,-")
    if len(text) > max_len:
        text = text[: max_len - 1].rstrip() + "…"
    return text


def _extract_prev_changed_from_snapshot(latest, previous=None):
    prev_val = _clean_diff_snippet(previous.extracted_text, max_len=220) if previous else "Prior baseline content"
    curr_val = _clean_diff_snippet(latest.extracted_text, max_len=220) if latest else ""

    diff_raw = (latest.diff_summary or "").strip() if latest else ""
    if diff_raw:
        minus_lines = [
            re.sub(r"^[-\s]+", "", ln).strip()
            for ln in diff_raw.splitlines()
            if re.match(r"^-(?!-)", ln.strip())
        ]
        plus_lines = [
            re.sub(r"^[+\s]+", "", ln).strip()
            for ln in diff_raw.splitlines()
            if re.match(r"^\+(?!\+)", ln.strip())
        ]
        if minus_lines:
            prev_val = _clean_diff_snippet(" | ".join(minus_lines), max_len=220)
        if plus_lines:
            curr_val = _clean_diff_snippet(" | ".join(plus_lines), max_len=220)

        if not minus_lines and not plus_lines:
            # Handle custom diff strings like "Old: ... | New: ..." or "Previous: ... -> Changed: ..."
            m_prev = re.search(r"(?:previous|old|before|from)\s*[:=\-]\s*(.+?)(?=\s*(?:\||->|=>|changed|new|after|to)\s*[:=\-]|$)", diff_raw, re.I)
            m_curr = re.search(r"(?:changed|new|after|to|current)\s*[:=\-]\s*(.+)$", diff_raw, re.I)
            if m_prev:
                prev_val = _clean_diff_snippet(m_prev.group(1), max_len=220)
            if m_curr:
                curr_val = _clean_diff_snippet(m_curr.group(1), max_len=220)
            if not m_prev and not m_curr:
                curr_val = _clean_diff_snippet(diff_raw, max_len=220)

    return prev_val, curr_val


def _build_portal_change_notices(monitored_sources, role_target_group=""):
    from government_sources.models import DemoGovNotice, WebsiteSnapshot
    from notifications.models import CitizenAlert

    notices = []
    seen_keys = set()
    demo_notice = DemoGovNotice.objects.order_by("-updated_at").first()

    for source in monitored_sources:
        snaps = list(source.snapshots.filter(is_published=True).order_by("-captured_at")[:2])
        if not snaps:
            continue
        latest = snaps[0]
        previous = snaps[1] if len(snaps) > 1 else None

        cls_lower = (latest.change_classification or "").strip().lower()
        is_changed = bool(
            (previous is not None and (
                previous.content_hash != latest.content_hash
                or previous.extracted_text != latest.extracted_text
                or bool(latest.diff_summary)
            ))
            or (cls_lower and cls_lower not in {"baseline captured", "no change", "unchanged"})
            or bool(latest.diff_summary)
        )
        if not is_changed:
            continue

        prev_val, curr_val = _extract_prev_changed_from_snapshot(latest, previous)
        explanation = _clean_diff_snippet(latest.ai_explanation or latest.change_classification, max_len=240)
        explanation = re.sub(r"\s*\(?Fallback synthesis used[^)]*\)?", "", explanation, flags=re.I).strip()

        demo_summary = ""
        if demo_notice and (source.target_group or "").lower() in {"student", (role_target_group or "").lower()}:
            demo_summary = (
                f"{demo_notice.scheme_title}: Income Limit ₹{demo_notice.income_limit:,}, "
                f"Required Docs {demo_notice.required_documents}, Last Date {demo_notice.deadline_text}"
            )

        key = (source.name.lower(), latest.id)
        if key in seen_keys:
            continue
        seen_keys.add(key)

        notices.append(
            {
                "source_name": source.name,
                "source_url": source.url,
                "classification": latest.change_classification or "Updated",
                "explanation": explanation or f"Official details for {source.name} were updated.",
                "previous_value": prev_val,
                "changed_value": curr_val,
                "demo_summary": demo_summary,
                "captured_at": latest.captured_at,
            }
        )

    # Also surface recent changed snapshots across sources if target_group varied slightly
    recent_snaps = (
        WebsiteSnapshot.objects.select_related("source")
        .filter(is_published=True)
        .exclude(change_classification__iexact="Baseline Captured")
        .exclude(change_classification__iexact="No Change")
        .order_by("-captured_at")[:6]
    )
    for snap in recent_snaps:
        src_obj = snap.source
        if not src_obj:
            continue
        tg = (src_obj.target_group or "").lower()
        rtg = (role_target_group or "").lower()
        if rtg and tg and rtg not in tg and tg not in rtg and tg not in {"all", "general", "citizen"}:
            continue
        key = (src_obj.name.lower(), snap.id)
        if key in seen_keys:
            continue
        seen_keys.add(key)

        older = (
            WebsiteSnapshot.objects.filter(source=src_obj, is_published=True, captured_at__lt=snap.captured_at)
            .order_by("-captured_at")
            .first()
        )
        prev_val, curr_val = _extract_prev_changed_from_snapshot(snap, older)
        explanation = _clean_diff_snippet(snap.ai_explanation or snap.change_classification, max_len=240)
        explanation = re.sub(r"\s*\(?Fallback synthesis used[^)]*\)?", "", explanation, flags=re.I).strip()

        notices.append(
            {
                "source_name": src_obj.name,
                "source_url": src_obj.url,
                "classification": snap.change_classification or "Updated",
                "explanation": explanation or f"Change detected on {src_obj.name}.",
                "previous_value": prev_val,
                "changed_value": curr_val,
                "demo_summary": "",
                "captured_at": snap.captured_at,
            }
        )

    # Include recent CitizenAlerts if no snapshot diff was formatted yet
    if not notices:
        alerts = CitizenAlert.objects.order_by("-created_at")[:3]
        for al in alerts:
            notices.append(
                {
                    "source_name": al.title,
                    "source_url": al.source_url or "#",
                    "classification": "Scan Alert",
                    "explanation": _clean_diff_snippet(al.message, max_len=240),
                    "previous_value": "Earlier portal state before re-scan",
                    "changed_value": _clean_diff_snippet(al.message, max_len=220),
                    "demo_summary": "",
                    "captured_at": al.created_at,
                }
            )

    notices.sort(key=lambda x: x["captured_at"], reverse=True)
    return notices[:6]


def _enrich_monitored_sources(monitored_sources):
    from government_sources.models import DemoGovNotice

    demo_notice = DemoGovNotice.objects.order_by("-updated_at").first()
    for s in monitored_sources:
        snaps = list(s.snapshots.filter(is_published=True).order_by("-captured_at")[:6])
        latest = snaps[0] if snaps else None
        s.latest_snapshot = latest
        s.latest_text = _clean_diff_snippet(latest.extracted_text, max_len=600) if latest else "No scanned snapshot captured yet."
        s.last_scanned_at = latest.captured_at if latest else s.created_at

        history_items = []
        for idx, snap in enumerate(snaps):
            prev_snap = snaps[idx + 1] if idx + 1 < len(snaps) else None
            prev_val, curr_val = _extract_prev_changed_from_snapshot(snap, prev_snap)
            summary = _clean_diff_snippet(snap.ai_explanation or snap.change_classification or "Snapshot recorded", max_len=220)
            summary = re.sub(r"\s*\(?Fallback synthesis used[^)]*\)?", "", summary, flags=re.I).strip()

            history_items.append(
                {
                    "classification": snap.change_classification or ("Baseline Captured" if not prev_snap else "Updated"),
                    "when": snap.captured_at,
                    "summary": summary,
                    "previous_value": prev_val,
                    "changed_value": curr_val,
                }
            )

        if demo_notice and (s.target_group or "").lower() == "student":
            history_items.insert(
                0,
                {
                    "classification": "Notice Update",
                    "when": demo_notice.updated_at,
                    "summary": f"{demo_notice.scheme_title}: {demo_notice.extra_note}",
                    "previous_value": "Prior scheme notice settings",
                    "changed_value": (
                        f"Income Limit ₹{demo_notice.income_limit:,} | Docs: {demo_notice.required_documents} | "
                        f"Last Date: {demo_notice.deadline_text} | Education: {demo_notice.allowed_education}"
                    ),
                },
            )

        s.change_history = history_items
        s.change_count = sum(
            1
            for h in history_items
            if (h["classification"] or "").strip().lower() not in {"baseline captured", "no change", "unchanged"}
        )
    return monitored_sources


def _resolve_active_source(request, monitored_sources):
    raw_id = (request.GET.get("source_id") or request.POST.get("source_id") or "").strip()
    if raw_id.isdigit():
        sid = int(raw_id)
        for s in monitored_sources:
            if s.id == sid:
                return s
        from government_sources.models import GovernmentSource
        found = GovernmentSource.objects.filter(pk=sid).first()
        if found:
            return found
    return active_source if 'active_source' in locals() else (monitored_sources[0] if monitored_sources else None)


def role_portal_view(request, role_slug="student"):
    meta = PORTAL_META.get(role_slug, PORTAL_META["student"])
    Scheme.objects.filter(title="PM YASASVI Post-Matric Scholarship").delete()
    scheme = Scheme.objects.filter(target_group__iexact=meta["target_group"]).first()

    user_data = {
        "role": meta["target_group"],
        "family_income": 200000,
        "education": "Undergraduate",
        "category": "General",
    }
    if request.user.is_authenticated and hasattr(request.user, "profile"):
        p = request.user.profile
        user_data["family_income"] = getattr(p, "family_income", user_data["family_income"])
        user_data["education"] = getattr(p, "education", user_data["education"])
        user_data["category"] = getattr(p, "category", user_data["category"])

    submitted = False
    src_data = None
    if request.method == "POST":
        src_data = request.POST
        submitted = True
    elif any(k in request.GET for k in ("family_income", "education", "category")):
        src_data = request.GET
        submitted = True

    if src_data is not None:
        raw_inc = re.sub(r"[^0-9]", "", str(src_data.get("family_income") or ""))
        if raw_inc:
            user_data["family_income"] = int(raw_inc)
        if "education" in src_data:
            user_data["education"] = str(src_data.get("education") or "").strip()
        if "category" in src_data:
            user_data["category"] = str(src_data.get("category") or "").strip()

    monitored_sources = list(
        GovernmentSource.objects.filter(target_group__iexact=meta["target_group"]).order_by("-id")
    )
    if not monitored_sources and role_slug == "farmer":
        monitored_sources = list(GovernmentSource.objects.filter(name__icontains="KISAN").order_by("-id"))

    if scheme:
        elig = check_eligibility(user_data, scheme)
    elif submitted or monitored_sources:
        elig = _evaluate_portal_eligibility(role_slug, meta, user_data)
    else:
        elig = None

    active_source = _resolve_active_source(request, monitored_sources)
    details = _build_portal_snapshot_details(role_slug, meta, scheme, monitored_sources, selected_source=active_source)
    alerts = CitizenAlert.objects.order_by("-created_at")[:5]

    for src in monitored_sources:
        src.direct_apply_url = resolve_direct_application_url(getattr(src, 'url', ''), role_slug if 'role_slug' in locals() else 'general')
    context = {
        "meta": meta,
        "scheme": scheme,
        "user_data": user_data,
        "elig": elig,
        "alerts": alerts,
        "monitored_sources": monitored_sources,
        "active_source": active_source,
        **details,
    }
    return render(request, "citizen/dashboard.html", context)

def _evaluate_portal_eligibility(slug: str, meta: dict, user_data: dict):
    grp = meta.get("target_group") or meta.get("title") or slug.title()
    raw_income = str(user_data.get("family_income", "230000"))
    income_digits = re.sub(r"[^0-9]", "", raw_income)
    income_val = int(income_digits) if income_digits else 230000

    edu_val = (user_data.get("education") or "").strip()
    cat_val = (user_data.get("category") or "").strip()

    sources = list(GovernmentSource.objects.filter(target_group__iexact=grp))
    if not sources and slug == "farmer":
        sources = list(GovernmentSource.objects.filter(name__icontains="KISAN"))

    snap_text = ""
    source_label = grp
    if sources:
        source_label = sources[0].name
        snap = WebsiteSnapshot.objects.filter(source=sources[0]).order_by("-captured_at").first()
        if snap and snap.extracted_text:
            snap_text = re.sub(r"\s+", " ", snap.extracted_text).strip()

    cap = None
    m_lakh = re.search(
        r"(?:income|limit|cap|within|below|up to)[^\n.]{0,50}?(\d+(?:\.\d+)?)\s*(?:lakh|lakhs|lac)",
        snap_text,
        re.IGNORECASE,
    )
    if m_lakh:
        cap = int(float(m_lakh.group(1)) * 100000)

    if slug == "farmer" and edu_val.lower() == "undergraduate" and not cat_val.lower().startswith("land"):
        return {
            "status": f"{source_label}: Review Landholding & Farmer Category",
            "level": "warning",
            "impact_note": (
                f"Submitted income ₹{income_val:,}, beneficiary type '{edu_val or 'Not specified'}', "
                f"and focus '{cat_val or 'Not specified'}'. PM-KISAN requires cultivable land ownership "
                f"records, Aadhaar e-KYC, and active bank seeding rather than a student degree."
            ),
            "disclaimer": "Checked from your submitted inputs and indexed portal snapshot; verify official details on pmkisan.gov.in.",
        }

    if cap is not None:
        within_cap = income_val <= cap
        return {
            "status": f"{source_label}: {'Eligible / Within Limit' if within_cap else 'Above Indexed Income Limit'}",
            "level": "success" if within_cap else "warning",
            "impact_note": (
                f"Submitted annual income ₹{income_val:,} vs. indexed limit ₹{cap:,} "
                f"(Beneficiary: {edu_val or 'Any'}, Category: {cat_val or 'Any'})."
            ),
            "disclaimer": "Grounded in the latest indexed snapshot; verify official circular rules before applying.",
        }

    return {
        "status": f"{source_label}: Eligibility Check Recorded",
        "level": "info",
        "impact_note": (
            f"Evaluated for {grp} with annual income ₹{income_val:,}, "
            f"type '{edu_val or 'Any'}', and category '{cat_val or 'Any'}'."
        ),
        "disclaimer": "Verify document and e-KYC requirements on the official portal before submitting an application.",
    }


# --- Portal eligibility & snapshot helper ---
def _build_portal_snapshot_details(role_slug: str, meta: dict, scheme, monitored_sources, selected_source=None):
    info = _get_default_portal_info(role_slug) if "_get_default_portal_info" in globals() else {}
    primary_src = selected_source or (monitored_sources[0] if monitored_sources else None)

    url = (
        (primary_src.url if primary_src and getattr(primary_src, "url", None) else "")
        or (getattr(scheme, "official_url", "") if scheme and hasattr(scheme, "official_url") else "")
        or info.get("url")
        or "#"
    )
    department = (
        (getattr(primary_src, "department", "") if primary_src and hasattr(primary_src, "department") else "")
        or (getattr(scheme, "department", "") if scheme and hasattr(scheme, "department") else "")
        or info.get("department")
        or "—"
    )
    income_limit = (
        (f"₹{scheme.max_income:,}" if scheme and getattr(scheme, "max_income", None) else "")
        or info.get("income")
        or info.get("income_limit")
        or "—"
    )
    education = (
        (getattr(scheme, "education_level", "") if scheme and hasattr(scheme, "education_level") else "")
        or info.get("education")
        or "—"
    )

    default_info = {
        "url": url,
        "department": department,
        "income_limit": income_limit,
        "education": education,
    }

    snap_text = ""
    if primary_src:
        snap = WebsiteSnapshot.objects.filter(source=primary_src).order_by("-captured_at").first()
        if snap and getattr(snap, "extracted_text", None):
            snap_text = re.sub(r"\s+", " ", snap.extracted_text).strip()

    sentences = [
        s.strip(" -•:;")
        for s in re.split(r"(?<=[.!?])\s+|\s+\|\s+|\s+—\s+", snap_text)
        if len(s.strip(" -•:;")) > 15
    ]

    req_kw = (
        "eligib", "qualif", "income", "limit", "document", "certificate",
        "aadhaar", "land", "age", "category", "required", "proof", "record", "beneficiar",
    )
    proc_kw = (
        "apply", "application", "register", "registration", "step", "procedure",
        "process", "submit", "portal", "login", "verify", "e-kyc", "status",
    )

    site_requirements = [s[:240] for s in sentences if any(k in s.lower() for k in req_kw)][:4]
    site_procedures = [s[:240] for s in sentences if any(k in s.lower() for k in proc_kw)][:4]
    site_important_info = [s[:220] for s in sentences[:5]]

    if not site_requirements and snap_text:
        site_requirements = [snap_text[:240]]
    if not site_procedures and snap_text:
        site_procedures = [snap_text[:240]]
    if not site_important_info and snap_text:
        site_important_info = [snap_text[:220]]

    return {
        "default_info": default_info,
        "site_requirements": site_requirements,
        "site_procedures": site_procedures,
        "site_important_info": site_important_info,
        "eligibility_fallback": "No snapshot text captured yet — run a scan in Admin Website Monitor.",
        "procedure_fallback": "No procedure steps captured yet — run a scan in Admin Website Monitor.",
    }


def _evaluate_portal_eligibility(slug: str, meta: dict, user_data: dict):
    grp = meta.get("target_group") or meta.get("title") or slug.title()
    raw_income = str(user_data.get("family_income", "200000"))
    income_digits = re.sub(r"[^0-9]", "", raw_income)
    income_val = int(income_digits) if income_digits else 200000

    edu_val = (user_data.get("education") or "").strip()
    cat_val = (user_data.get("category") or "").strip()

    sources = list(GovernmentSource.objects.filter(target_group__iexact=grp).order_by("-id"))
    if not sources and slug == "farmer":
        sources = list(GovernmentSource.objects.filter(name__icontains="KISAN").order_by("-id"))

    snap_text = ""
    source_label = grp
    if sources:
        source_label = sources[0].name
        snap = WebsiteSnapshot.objects.filter(source=sources[0]).order_by("-captured_at").first()
        if snap and snap.extracted_text:
            snap_text = re.sub(r"\s+", " ", snap.extracted_text).strip()

    cap = None
    m_lakh = re.search(
        r"(?:income|limit|cap|within|below|up to)[^\n.]{0,50}?(\d+(?:\.\d+)?)\s*(?:lakh|lakhs|lac)",
        snap_text,
        re.IGNORECASE,
    )
    if m_lakh:
        cap = int(float(m_lakh.group(1)) * 100000)

    if slug == "farmer" and edu_val.lower() == "undergraduate" and not cat_val.lower().startswith("land"):
        return {
            "status": f"{source_label}: Review Landholding & Farmer Category",
            "level": "warning",
            "impact_note": (
                f"Submitted income ₹{income_val:,}, beneficiary type '{edu_val or 'Not specified'}', "
                f"and focus '{cat_val or 'Not specified'}'. PM-KISAN requires cultivable land ownership "
                f"records, Aadhaar e-KYC, and active bank seeding rather than a student degree."
            ),
            "disclaimer": "Checked from your submitted inputs and indexed portal snapshot; verify official details on pmkisan.gov.in.",
        }

    if cap is not None:
        within_cap = income_val <= cap
        return {
            "status": f"{source_label}: {'Eligible / Within Limit' if within_cap else 'Above Indexed Income Limit'}",
            "level": "success" if within_cap else "warning",
            "impact_note": (
                f"Submitted annual income ₹{income_val:,} vs. indexed limit ₹{cap:,} "
                f"(Beneficiary: {edu_val or 'Any'}, Category: {cat_val or 'Any'})."
            ),
            "disclaimer": "Grounded in the latest indexed snapshot; verify official circular rules before applying.",
        }

    return {
        "status": f"{source_label}: Eligibility Check Recorded",
        "level": "info",
        "impact_note": (
            f"Evaluated for {grp} with annual income ₹{income_val:,}, "
            f"type '{edu_val or 'Any'}', and category '{cat_val or 'Any'}'."
        ),
        "disclaimer": "Verify document and e-KYC requirements on the official portal before submitting an application.",
    }
