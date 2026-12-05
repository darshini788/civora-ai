import re
TRANSLATIONS = {
    "en": {
        "lang_label": "English",
        "switch_portal": "Switch Citizen Portal",
        "eligibility_title": "Personalized Eligibility & Impact Check",
        "check_btn": "Check Eligibility & Impact",
        "docs_title": "Smart Document Readiness Checklist",
        "docs_hint": "Verify your documents before visiting the official portal.",
        "monitored_title": "Added Monitored Websites",
        "updates_title": "Latest AI Policy & Rule Updates",
        "ask_ai": "Ask AI Citizen Assistant",
        "draft_req": "Draft Action Request",
        "open_url": "Open Official URL",
        "admin_monitor": "Admin Website Monitor",
    },
    "kn": {
        "lang_label": "ಕನ್ನಡ (Kannada)",
        "switch_portal": "ನಾಗರಿಕ ಪೋರ್ಟಲ್ ಬದಲಾಯಿಸಿ",
        "eligibility_title": "ವೈಯಕ್ತಿಕ ಅರ್ಹತೆ ಮತ್ತು ಪರಿಣಾಮ ಪರಿಶೀಲನೆ",
        "check_btn": "ಅರ್ಹತೆಯನ್ನು ಪರಿಶೀಲಿಸಿ",
        "docs_title": "ಸ್ಮಾರ್ಟ್ ದಾಖಲೆ ಸಿದ್ಧತಾ ಪಟ್ಟಿ",
        "docs_hint": "ಅಧಿಕೃತ ಪೋರ್ಟಲ್‌ಗೆ ಭೇಟಿ ನೀಡುವ ಮೊದಲು ನಿಮ್ಮ ದಾಖಲೆಗಳನ್ನು ಪರಿಶೀಲಿಸಿ.",
        "monitored_title": "ಮೇಲ್ವಿಚಾರಣೆ ಮಾಡಲಾದ ವೆಬ್‌ಸೈಟ್‌ಗಳು",
        "updates_title": "ಇತ್ತೀಚಿನ AI ನೀತಿ ಮತ್ತು ನಿಯಮ ಬದಲಾವಣೆಗಳು",
        "ask_ai": "AI ನಾಗರಿಕ ಸಹಾಯಕರನ್ನು ಕೇಳಿ",
        "draft_req": "ಅರ್ಜಿ / ದೂರು ಕರಡು ರಚಿಸಿ",
        "open_url": "ಅಧಿಕೃತ ವೆಬ್‌ಸೈಟ್ ತೆರೆಯಿರಿ",
        "admin_monitor": "ನಿರ್ವಾಹಕ ವೆಬ್‌ಸೈಟ್ ಮಾನಿಟರ್",
    },
    "hi": {
        "lang_label": "हिंदी (Hindi)",
        "switch_portal": "नागरिक पोर्टल बदलें",
        "eligibility_title": "व्यक्तिगत पात्रता और प्रभाव जांच",
        "check_btn": "पात्रता जांचें",
        "docs_title": "स्मार्ट दस्तावेज़ तैयारी सूची",
        "docs_hint": "आधिकारिक पोर्टल पर जाने से पहले अपने दस्तावेज़ों की जांच करें।",
        "monitored_title": "निगरानी की गई वेबसाइटें",
        "updates_title": "नवीनतम AI नीति और नियम अपडेट",
        "ask_ai": "AI नागरिक सहायक से पूछें",
        "draft_req": "आवेदन / शिकायत ड्राफ्ट करें",
        "open_url": "आधिकारिक वेबसाइट खोलें",
        "admin_monitor": "एडमिन वेबसाइट मॉनिटर",
    },
}

DEFAULT_DOCS_BY_GROUP = {
    "Student": [
        {"name": "Aadhaar Card (Linked to Mobile & Bank NPCI)", "warning": "Ensure Aadhaar-bank seeding is active for DBT scholarship transfer."},
        {"name": "Annual Family Income Certificate", "warning": "Certificates older than 12 months from Tehsildar/Revenue office are rejected."},
        {"name": "Caste / Category Certificate (if applicable)", "warning": "Must match state/central format required by the scheme."},
        {"name": "Previous Year Marksheet & Institution Bonafide", "warning": "Institute verification on NSP/state portal is mandatory."},
    ],
    "Farmer": [
        {"name": "Aadhaar Card & e-KYC Confirmation", "warning": "Incomplete e-KYC blocks installment disbursement."},
        {"name": "Landholding Record (RTC / Pahani / Khatauni)", "warning": "Name must match Aadhaar record."},
        {"name": "Aadhaar-Seeded Bank Account Passbook", "warning": "DBT payments fail if NPCI mapping is inactive."},
    ],
    "Pensioner": [
        {"name": "PPO (Pension Payment Order) Number", "warning": "Keep PPO and bank branch details handy."},
        {"name": "Annual Life Certificate (Jeevan Pramaan)", "warning": "Must be renewed every November to avoid pension hold."},
        {"name": "Aadhaar & Age Proof", "warning": "Verify mobile number is linked for OTP authentication."},
    ],
    "MSME": [
        {"name": "Udyam Registration Certificate", "warning": "Verify NIC activity code matches your business operation."},
        {"name": "PAN & GSTIN (if applicable)", "warning": "Details must align with Udyam portal records."},
        {"name": "Current Bank Account Statement / Project Report", "warning": "Required for credit/subsidy schemes."},
    ],
    "General": [
        {"name": "Aadhaar Card / Valid Government ID", "warning": "Ensure address and mobile number are up to date."},
        {"name": "Address / Residence Proof", "warning": "Keep scanned PDF under 2 MB for portal uploads."},
        {"name": "Supporting Grievance / Application Reference", "warning": "Attach previous acknowledgement slips if filing a follow-up."},
    ],
}


def get_lang(request) -> str:
    lang = request.GET.get("lang") or request.session.get("ui_lang", "en")
    if lang not in TRANSLATIONS:
        lang = "en"
    request.session["ui_lang"] = lang
    return lang


def build_doc_checklist(target_group: str, scheme=None, has_sources: bool = True) -> list[dict]:
    if not has_sources:
        return []
    items = list(DEFAULT_DOCS_BY_GROUP.get(target_group, DEFAULT_DOCS_BY_GROUP["General"]))
    if scheme and getattr(scheme, "required_documents", ""):
        custom_docs = [d.strip() for d in scheme.required_documents.split(",") if d.strip()]
        if custom_docs:
            items = [
                {"name": d, "warning": "Verify validity date and clear scanned copy before uploading."}
                for d in custom_docs
            ]
    return items


def _extract_cap_from_snapshots(monitored_sources, default_cap: int = 250000) -> tuple[int, str]:
    try:
        from government_sources.models import WebsiteSnapshot
    except Exception:
        return default_cap, "Standard benchmark"

    if not monitored_sources:
        return default_cap, "Standard benchmark"

    for src in monitored_sources:
        snap = WebsiteSnapshot.objects.filter(source=src).order_by("-captured_at").first()
        if not snap or not snap.extracted_text:
            continue
        txt = snap.extracted_text
        # Look for explicit lakh / rupee income limits in indexed text
        m_lakh = re.search(r"(?:income|limit|cap|within|below|up to)[^\n.]{0,60}?(\d+(?:\.\d+)?)\s*(?:lakh|lakhs|lac)", txt, re.IGNORECASE)
        if m_lakh:
            val = int(float(m_lakh.group(1)) * 100000)
            return val, f"Extracted from {src.name} snapshot"
        m_rs = re.search(r"(?:income|limit|cap|within|below|up to)[^\n.]{0,50}?(?:₹|rs\.?|inr)\s*([\d,]+)", txt, re.IGNORECASE)
        if m_rs:
            digits = m_rs.group(1).replace(",", "")
            if digits.isdigit() and int(digits) >= 10000:
                return int(digits), f"Extracted from {src.name} snapshot"

    return default_cap, f"Default portal reference ({monitored_sources[0].name})"


def build_proactive_impact(user_data: dict, scheme=None, monitored_sources=None) -> dict:
    income = int(user_data.get("family_income", 200000) or 0)
    edu = str(user_data.get("education", "")).strip()
    cat = str(user_data.get("category", "")).strip()

    if scheme:
        cap = int(scheme.max_income or 250000)
        income_ok = income <= cap
        edu_ok = (not scheme.allowed_education) or (edu.lower() in scheme.allowed_education.lower()) or ("all" in scheme.allowed_education.lower())
        cat_ok = (not scheme.allowed_categories) or (cat.lower() in scheme.allowed_categories.lower()) or ("all" in scheme.allowed_categories.lower())
        all_ok = income_ok and edu_ok and cat_ok
        near_cap = income_ok and (income >= int(cap * 0.85))
        if all_ok and not near_cap:
            status = "Eligible — Ready to Apply"
            level = "success"
            impact_note = f"Your income (₹{income:,}) is safely within the ₹{cap:,} scheme limit."
        elif all_ok and near_cap:
            status = "At Risk — Near Income Cap"
            level = "warning"
            impact_note = f"Your income (₹{income:,}) is within 15% of the ₹{cap:,} cap. Any upward revision or stricter rule update could affect eligibility."
        else:
            status = "Newly Ineligible / Rule Mismatch"
            level = "danger"
            impact_note = f"One or more criteria (Income cap ₹{cap:,}, Education: {scheme.allowed_education}, Category: {scheme.allowed_categories}) do not match your profile."
        return {
            "status": status,
            "level": level,
            "impact_note": impact_note,
            "conditions": {"income": income_ok, "education": edu_ok, "category": cat_ok},
            "cap": cap,
            "disclaimer": "Pre-check based on indexed scheme thresholds. Verify final eligibility on the official portal.",
        }

    detected_cap, cap_source = _extract_cap_from_snapshots(monitored_sources, 250000)
    default_cap = detected_cap
    income_ok = income <= default_cap
    src_count = len(monitored_sources) if monitored_sources else 0
    return {
        "status": "Pre-Check Passed (Standard ₹2.5L Cap)" if income_ok else "Above Standard ₹2.5L Cap",
        "level": "success" if income_ok else "warning",
        "impact_note": (
            f"Checked against {src_count} monitored official source(s) using ₹{default_cap:,} threshold ({cap_source}). "
            "Open the official portal link to confirm scheme-specific cutoffs."
        ),
        "conditions": {"income": income_ok, "education": bool(edu), "category": bool(cat)},
        "cap": default_cap,
        "disclaimer": "Add a scheme or check the indexed official URL for exact statutory cutoffs.",
    }

def get_source_freshness(monitored_sources) -> list[dict]:
    items = []
    if not monitored_sources:
        return items
    try:
        from government_sources.models import WebsiteSnapshot
    except Exception:
        WebsiteSnapshot = None

    for src in monitored_sources:
        snap = None
        if WebsiteSnapshot is not None:
            snap = WebsiteSnapshot.objects.filter(source=src).order_by("-captured_at").first()
        captured_str = (
            snap.captured_at.strftime("%d %b %Y, %I:%M %p")
            if (snap and getattr(snap, "captured_at", None))
            else "Not scanned yet"
        )
        items.append({
            "name": src.name,
            "url": src.url,
            "last_scanned": captured_str,
            "note": (
                "External portal content reflects what its own administrator has published at scan time. "
                "If a rule/deadline changed offline or the external site is un-updated, verify circulars or draft a follow-up request."
            ),
        })
    return items
