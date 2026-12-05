import re

PORTAL_CONFIGS = {
    "student": {
        "label": "Student Portal",
        "badge": "Scholarships & Education",
        "default_cap": 250000,
        "income_label": "Annual Family Income (₹)",
        "field1_label": "Education Level",
        "field1_options": ["Post-Matric / Undergraduate", "Diploma / ITI", "Postgraduate", "School (Class 9–12)"],
        "field2_label": "Category",
        "field2_options": ["General", "OBC", "EBC", "DNT", "SC", "ST"],
        "checklist": [
            ("Aadhaar Card (NPCI DBT Linked)", "Required for OTR verification & Direct Benefit Transfer."),
            ("Income Certificate", "Verify annual family income limit & validity period."),
            ("Category / Caste Certificate", "Required when applying under reserved or scholarship categories."),
            ("Marksheet & Bonafide Certificate", "Previous qualifying marks & current institution enrollment proof."),
        ],
        "no_source_note": "No dedicated website added specifically for Student Portal yet; showing student portal rules and any linked scholarship sources.",
    },
    "farmer": {
        "label": "Farmer Portal",
        "badge": "Agriculture & Crop Support",
        "default_cap": 200000,
        "income_label": "Annual Household Income (₹)",
        "field1_label": "Landholding / Farmer Type",
        "field1_options": ["Small & Marginal Farmer", "Tenant / Sharecropper", "Landowner", "FPO / Cooperative Member"],
        "field2_label": "Crop / Season Focus",
        "field2_options": ["Kharif / Rabi Crops", "Horticulture / Plantation", "Dairy / Livestock", "Irrigation / Micro-Irrigation"],
        "checklist": [
            ("Land Record / RTC (Pahani) & Survey No.", "Proof of cultivable land or tenancy arrangement."),
            ("Aadhaar & e-KYC / DBT Bank Account", "Required for subsidy & installment credit verification."),
            ("Crop / Sowing Details", "Season crop declaration or soil health card details."),
            ("Caste / Farmer ID Certificate (If Applicable)", "Needed for category-linked agricultural subsidies."),
        ],
        "no_source_note": "No dedicated agriculture website added for Farmer Portal yet. Add a farmer/agriculture portal URL in Admin Website Monitor to scan live agricultural notices.",
    },
    "pensioner": {
        "label": "Pensioner Portal",
        "badge": "Social Security & Senior Support",
        "default_cap": 150000,
        "income_label": "Annual Pension / Family Income (₹)",
        "field1_label": "Beneficiary Category",
        "field1_options": ["Senior Citizen (60+)", "Widow Pension", " differently-abled / Divyang", "Retired / Social Pension"],
        "field2_label": "Verification Status",
        "field2_options": ["Life Certificate Due", "Bank Aadhaar Seeded", "Address / Record Update"],
        "checklist": [
            ("Age / Date of Birth Proof", "Aadhaar, birth certificate, or school/service record."),
            ("Life Certificate (Jeevan Pramaan) & Bank Passbook", "Ensures uninterrupted monthly pension credit."),
            ("Income / Domicile / Category Proof", "As required by the specific state or central pension scheme."),
            ("Disability Certificate (If Applicable)", "UDID or medical board certificate for divyang pension."),
        ],
        "no_source_note": "No dedicated pension website added for Pensioner Portal yet. Add a pension/social welfare URL in Admin Website Monitor to track live pension rules.",
    },
    "msme": {
        "label": "Small Business (MSME) Portal",
        "badge": "Enterprise, Trade & MSME",
        "default_cap": 1000000,
        "income_label": "Annual Turnover / Income Reference (₹)",
        "field1_label": "Enterprise Type",
        "field1_options": ["Micro Enterprise", "Small Enterprise", "Trading / Service Unit", "Startup / Artisan"],
        "field2_label": "Registration / Compliance",
        "field2_options": ["Udyam Registered", "GST Registered", "New Unit Setup"],
        "checklist": [
            ("Udyam / Business Registration Details", "Enterprise classification and activity code."),
            ("PAN, Aadhaar & Current Bank Account", "Required for business banking, subsidies, and credit schemes."),
            ("GST / Trade License / Premises Proof", "Shop/establishment or local municipal license if applicable."),
            ("Financial / Project / Machinery Quotations", "Needed when applying for working capital or equipment grants."),
        ],
        "no_source_note": "No dedicated MSME/business website added for Small Business Portal yet. Add an MSME/industry portal URL in Admin Website Monitor to scan live updates.",
    },
    "general": {
        "label": "General Citizen Portal",
        "badge": "Public Services & Civic Notices",
        "default_cap": 300000,
        "income_label": "Annual Household Income (₹)",
        "field1_label": "Service Type",
        "field1_options": ["Certificates & IDs", "Public Welfare / Utility", "Grievance / Tracking", "General Circulars"],
        "field2_label": "Jurisdiction",
        "field2_options": ["State / Local", "Central / National", "Both"],
        "checklist": [
            ("Identity & Address Proof", "Aadhaar, voter ID, passport, or utility bill."),
            ("Income / Domicile Certificate", "Required for income-linked citizen services or concessions."),
            ("Application / Reference Receipt", "Keep acknowledgement IDs for status tracking."),
            ("Supporting Supporting Circular / Form", "Check official department notice for service-specific forms."),
        ],
        "no_source_note": "No dedicated general citizen website added yet. Add a citizen service URL in Admin Website Monitor to track live public notices.",
    },
}


def normalize_role_slug(role_slug: str | None) -> str:
    s = (role_slug or "general").strip().lower()
    if s in ("small-business", "small_business", "business", "msme"):
        return "msme"
    if s in PORTAL_CONFIGS:
        return s
    return "general"


def filter_sources_for_role(all_sources, role_slug: str):
    key = normalize_role_slug(role_slug)
    role_keywords = {
        "student": ("student", "scholarship", "nsp", "yasasvi", "education", "college", "university", "matric"),
        "farmer": ("farmer", "kisan", "agri", "agriculture", "crop", "land", "irrigation", "mandi"),
        "pensioner": ("pension", "senior", "elder", "widow", "divyang", "jeevan", "old age"),
        "msme": ("msme", "udyam", "business", "enterprise", "startup", "industry", "trade", "gst"),
        "general": ("citizen", "general", "service", "grievance", "public", "civic"),
    }[key]

    matched = []
    for src in all_sources:
        blob = f"{getattr(src, 'name', '')} {getattr(src, 'department', '')} {getattr(src, 'target_group', '')} {getattr(src, 'url', '')}".lower()
        tg = (getattr(src, "target_group", "") or "").lower()
        if tg == key or any(kw in blob for kw in role_keywords):
            matched.append(src)
    return matched


def evaluate_portal_eligibility(role_slug: str, role_sources, income: int, field1: str = "", field2: str = ""):
    key = normalize_role_slug(role_slug)
    cfg = PORTAL_CONFIGS[key]
    cap = cfg["default_cap"]
    source_used = f"{cfg['label']} baseline (₹{cap:,})"

    try:
        from government_sources.models import WebsiteSnapshot
    except Exception:
        WebsiteSnapshot = None

    if role_sources and WebsiteSnapshot is not None:
        for src in role_sources:
            snap = WebsiteSnapshot.objects.filter(source=src).order_by("-captured_at").first()
            if snap and snap.extracted_text:
                m_lakh = re.search(
                    r"(?:income|limit|cap|within|below|up to)[^\n.]{0,60}?(\d+(?:\.\d+)?)\s*(?:lakh|lakhs|lac)",
                    snap.extracted_text,
                    re.IGNORECASE,
                )
                if m_lakh:
                    cap = int(float(m_lakh.group(1)) * 100000)
                    source_used = f"Scanned {src.name} snapshot"
                    break

    eligible = income <= cap
    status = "Eligible (Within Limit)" if eligible else "Above Reference Limit (Verify Scheme Rules)"
    detail = (
        f"For {cfg['label']} ({field1 or cfg['field1_options'][0]} / {field2 or cfg['field2_options'][0]}), "
        f"entered income ₹{income:,} is {'within' if eligible else 'above'} ₹{cap:,} [{source_used}]."
    )
    return {
        "role_key": key,
        "config": cfg,
        "cap": cap,
        "income": income,
        "eligible": eligible,
        "status": status,
        "detail": detail,
        "has_role_sources": bool(role_sources),
    }
