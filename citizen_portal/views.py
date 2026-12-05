import re

def _get_portal_data(target_keyword):
    from government_sources.models import GovernmentSource, WebsiteSnapshot
    try:
        source = GovernmentSource.objects.filter(name__icontains=target_keyword).first()
        if not source:
            return None, "No website found in the database for this portal.", "No website found."
        
        snap = WebsiteSnapshot.objects.filter(source=source).order_by('-captured_at').first()
        
        elig_text = "No eligibility information extracted yet. Please run the Scraper in Admin Website Monitor."
        proc_text = "No application procedure extracted yet. Please run the Scraper in Admin Website Monitor."
        
        if snap and snap.extracted_text:
            text = snap.extracted_text
            text = re.sub(r'\s+', ' ', text)
            sentences = re.split(r'(?<=[.!?])\s+', text)
            
            elig_matches = [s for s in sentences if any(w in s.lower() for w in ['eligib', 'income', 'document', 'certificate', 'category', 'family'])]
            proc_matches = [s for s in sentences if any(w in s.lower() for w in ['apply', 'procedure', 'step', 'register', 'portal', 'login'])]
            
            if elig_matches:
                elig_text = " ".join(elig_matches[:3])
            if proc_matches:
                proc_text = " ".join(proc_matches[:3])
                
        return source, elig_text, proc_text
    except Exception as e:
        return None, f"Error loading data: {str(e)}", "Error loading data."

def _build_dynamic_quick_questions():
    qs = []
    try:
        from government_sources.models import GovernmentSource
        for src in GovernmentSource.objects.all().order_by("-id")[:2]:
            qs.append(f"Give complete details and eligibility for {src.name}")
    except Exception:
        pass
    qs.extend([
        "What are the eligibility criteria and income limit?",
        "What documents are required to apply?",
        "How to apply and what is the last date / deadline?",
        "Is there any application fee?",
    ])
    return qs[:5]

from .portal_profiles import PORTAL_CONFIGS, normalize_role_slug, filter_sources_for_role, evaluate_portal_eligibility
from django.shortcuts import render
from schemes.models import Scheme
from government_sources.models import GovernmentSource
from alerts.models import RuleChangeAlert
from .utils import TRANSLATIONS, get_lang, build_doc_checklist, build_proactive_impact, get_source_freshness

PORTAL_META = {
    "student": {
        "title": "Student Portal",
        "badge": "Scholarships & Education",
        "icon": "🎓",
        "target_group": "Student",
        "default_edu": "Undergraduate",
    },
    "farmer": {
        "title": "Farmer Portal",
        "badge": "Agriculture & Rural Welfare",
        "icon": "🌾",
        "target_group": "Farmer",
        "default_edu": "Any",
    },
    "pensioner": {
        "title": "Pensioner Portal",
        "badge": "Senior Citizens & Social Security",
        "icon": "🧓",
        "target_group": "Pensioner",
        "default_edu": "Any",
    },
    "msme": {
        "title": "Small Business (MSME)",
        "badge": "Enterprise & Credit Support",
        "icon": "🏪",
        "target_group": "MSME",
        "default_edu": "Any",
    },
    "general": {
        "title": "General Citizen Portal",
        "badge": "Public Services & Grievances",
        "icon": "🏛️",
        "target_group": "General",
        "default_edu": "Any",
    },
}


def home_view(request):
    lang = get_lang(request)
    t = TRANSLATIONS[lang]
    portals = []
    for slug, meta in PORTAL_META.items():
        grp = meta["target_group"]
        portals.append({
            "slug": slug,
            **meta,
            "source_count": GovernmentSource.objects.filter(target_group__iexact=grp).count(),
            "alert_count": RuleChangeAlert.objects.filter(target_group__iexact=grp).count(),
        })
    for _s in monitored_sources:
        _s.direct_apply_url = resolve_direct_application_url(getattr(_s, 'url', ''), role_slug if 'role_slug' in locals() else 'general')
    return render(request, "citizen/home.html", {"portals": portals, "lang": lang, "t": t})


PORTAL_DEFAULT_APPLY_URLS = {
    "student": "https://scholarships.gov.in/ApplicationForm/",
    "farmer": "https://pmkisan.gov.in/",
    "pensioner": "https://nsap.nic.in/",
    "msme": "https://udyamregistration.gov.in/",
    "general": "https://services.india.gov.in/",
}


def _resolve_apply_url_for_url(raw_url: str, slug: str = "general") -> str:
    candidate = (raw_url or "").strip()
    if candidate and candidate != "#":
        return candidate
    return PORTAL_DEFAULT_APPLY_URLS.get((slug or "general").lower(), "https://services.india.gov.in/")


def _resolve_apply_url(monitored_sources: list, fallback_url: str = "", slug: str = "general") -> str:
    candidate = (fallback_url or "").strip()
    if candidate and candidate != "#":
        return candidate
    if monitored_sources:
        src_url = (getattr(monitored_sources[0], "url", "") or "").strip()
        if src_url and src_url != "#":
            return src_url
    return PORTAL_DEFAULT_APPLY_URLS.get((slug or "general").lower(), "https://services.india.gov.in/")

DOMAIN_APPLICATION_PATHS = {
    "ssp.karnataka.gov.in": "https://ssp.postmatric.karnataka.gov.in/signin.aspx",
    "ssp.postmatric.karnataka.gov.in": "https://ssp.postmatric.karnataka.gov.in/signin.aspx",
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


def portal_dashboard_view(request, slug):
    lang = get_lang(request)
    t = TRANSLATIONS[lang]
    meta = PORTAL_META.get(slug, PORTAL_META["general"])
    grp = meta["target_group"]

    scheme = Scheme.objects.filter(target_group__iexact=grp).first()
    monitored_sources = list(GovernmentSource.objects.filter(target_group__iexact=grp).order_by("-id"))
    alerts = RuleChangeAlert.objects.filter(target_group__iexact=grp).order_by("-created_at")[:6]

    default_focus = meta["default_edu"] if slug == "student" else ("Small / Marginal Farmer" if slug == "farmer" else "General")
    default_group_focus = "OBC" if slug == "student" else ("All Landholding Farmers" if slug == "farmer" else "General")
    user_data = {
        "family_income": request.POST.get("family_income", "200000"),
        "education": request.POST.get("education", default_focus),
        "category": request.POST.get("category", default_group_focus),
    }
    _site_state = _build_website_portal_state(slug, grp, monitored_sources, user_data)
    elig = _site_state["elig"]

    checklist = build_doc_checklist(grp, scheme=scheme, has_sources=bool(monitored_sources))
    source_freshness = get_source_freshness(monitored_sources)

    return render(
        request,
        "citizen/dashboard.html",
        {
            "slug": slug,
            "meta": meta,
            "scheme": scheme,
            "monitored_sources": monitored_sources,
            "alerts": alerts,
            "user_data": user_data,
            "elig": elig,
            "site_procedures": _site_state["site_procedures"],
            "site_requirements": _site_state["site_requirements"],
            "portal_empty_message": _site_state["empty_message"],
            "eligibility_fallback": _site_state["eligibility_fallback"],
            "procedure_fallback": _site_state["procedure_fallback"],
            "checklist": checklist,
            "source_freshness": source_freshness,
            "apply_url": _resolve_apply_url(monitored_sources, slug=slug),
            "apply_target_name": (
                monitored_sources[0].name if monitored_sources
                else (scheme.title if scheme else meta.get("title", "Official Portal"))
            ),
            "lang": lang,
            "t": t,
        },
    )

# --- Website-scoped portal eligibility & requirements ---
import re as _re
from government_sources.models import WebsiteSnapshot as _WebsiteSnapshot


def _portal_input_defaults(slug: str, meta: dict) -> tuple[str, str]:
    if slug == "student":
        return meta.get("default_edu", "Undergraduate"), "OBC"
    if slug == "farmer":
        return "Small / Marginal Farmer", "All Landholding Farmers"
    if slug == "pensioner":
        return "Senior / Social Security Beneficiary", "All Eligible Pensioners"
    if slug == "msme":
        return "Micro / Small Enterprise", "Udyam Registered"
    return meta.get("default_edu", "Any"), "General"


def _build_website_portal_state(slug: str, grp: str, monitored_sources: list, user_data: dict):
    if not monitored_sources:
        return {
            "elig": None,
            "site_procedures": [],
            "site_requirements": [],
            "empty_message": f"No website added or scanned for {grp} portal yet. Add a website in Admin Website Monitor.",
            "eligibility_fallback": f"No website linked to the {grp} portal yet. Add and scan a source in Admin Website Monitor.",
            "procedure_fallback": f"No procedure steps available yet for {grp} portal.",
        }

    src = monitored_sources[0]
    snap = _WebsiteSnapshot.objects.filter(source=src).order_by("-captured_at").first()
    raw_text = _re.sub(r"\s+", " ", (snap.extracted_text or "") if snap else "").strip()
    sentences = [s.strip() for s in _re.split(r"(?<=[.!?])\s+|\s+\|\s+", raw_text) if len(s.strip()) > 18]

    proc_kw = (
        "apply", "application", "register", "registration", "step",
        "procedure", "process", "submit", "portal", "login", "verify", "e-kyc",
    )
    req_kw = (
        "eligib", "qualif", "income", "limit", "document", "certificate",
        "aadhaar", "land", "age", "category", "required", "proof", "record", "installment",
    )

    site_procedures = [s[:240] for s in sentences if any(k in s.lower() for k in proc_kw)][:4]
    site_requirements = [s[:240] for s in sentences if any(k in s.lower() for k in req_kw)][:4]

    income_val = int(_re.sub(r"[^0-9]", "", str(user_data.get("family_income", "200000"))) or 200000)
    cap = None
    m_lakh = _re.search(
        r"(?:income|limit|cap|within|below|up to)[^\n.]{0,50}?(\d+(?:\.\d+)?)\s*(?:lakh|lakhs|lac)",
        raw_text,
        _re.IGNORECASE,
    )
    if m_lakh:
        cap = int(float(m_lakh.group(1)) * 100000)

    if cap is not None:
        ok = income_val <= cap
        elig = {
            "status": f"{src.name}: {'Within Indexed Limit' if ok else 'Above Indexed Limit'}",
            "level": "success" if ok else "warning",
            "cap": cap,
            "impact_note": f"Evaluated against scanned snapshot of {src.name} ({src.url}) using detected limit ₹{cap:,}.",
            "conditions": {
                "income": ok,
                "education": True,
                "category": True,
            },
            "disclaimer": "Grounded in the latest scanned snapshot of this specific website; verify official notices before applying.",
        }
    elif raw_text:
        elig = {
            "status": f"{src.name}: Indexed Source Criteria Available",
            "level": "info",
            "cap": "Not specified on page",
            "impact_note": f"Scanned snapshot text from {src.name} ({src.url}) does not list a single numeric income cap; review the extracted eligibility/requirement lines below.",
            "conditions": {
                "income": True,
                "education": True,
                "category": True,
            },
            "disclaimer": "Grounded only in this website's scanned content.",
        }
    else:
        elig = {
            "status": f"{src.name}: Website Added (Snapshot Text Pending)",
            "level": "secondary",
            "cap": "Pending scan",
            "impact_note": f"{src.name} is linked to this portal, but no extracted page text snapshot is stored yet. Run a scan in Admin Website Monitor.",
            "conditions": {
                "income": False,
                "education": False,
                "category": False,
            },
            "disclaimer": "No snapshot text indexed yet for this website.",
        }

    site_important_info = []
    if raw_text:
        for s in sentences:
            low = s.lower()
            if any(k in low for k in (
                "pm kisan", "samman nidhi", "beneficiar", "installment", "land",
                "aadhaar", "e-kyc", "register", "status", "department", "portal", "eligibility", "procedure"
            )):
                clean_s = s[:220]
                if clean_s not in site_important_info:
                    site_important_info.append(clean_s)
            if len(site_important_info) >= 5:
                break
        if not site_important_info:
            site_important_info = [s[:220] for s in sentences[:4]]

    return {
        "elig": elig,
        "site_procedures": site_procedures,
        "site_important_info": site_important_info,
        "site_requirements": site_requirements,
        "empty_message": "",
        "eligibility_fallback": (
            "No matching eligibility or document lines were found in the current snapshot — re-scan or verify on the official site."
            if raw_text
            else "No snapshot text captured yet — run a scan in Admin Website Monitor."
        ),
        "procedure_fallback": (
            "No step-by-step procedure lines were found in the current snapshot — re-scan or check the official portal."
            if raw_text
            else "No snapshot text captured yet — run a scan in Admin Website Monitor."
        ),
    }
