DEMO_CHANGE_RECORDS = {
    "CHG-2026-101": {
        "change_id": "CHG-2026-101",
        "portal": "Student Portal",
        "source_name": "PM YASASVI Post-Matric Scholarship 2026 (NSP)",
        "official_url": "https://scholarships.gov.in",
        "last_checked": "05 Dec 2026",
        "summary": "Application submission window & OTR verification guidance updated.",
        "old_version": [
            "Last date to submit student applications listed as 15-11-2026.",
            "OTR (One-Time Registration) status note showed pending institute verification instructions.",
            "Annual family income benchmark displayed as ₹2,50,000 for post-matric applicants.",
        ],
        "new_version": [
            "Last date to submit student applications updated to 30-11-2026 (verify portal circular for extensions).",
            "OTR (One-Time Registration) with Aadhaar + NPCI DBT bank-seeded account required prior to final submission.",
            "Annual family income benchmark remains ₹2,50,000; keep Income, Caste, Marksheet & Bonafide ready.",
        ],
        "diff_highlights": [
            "Deadline changed: 15-11-2026 -> 30-11-2026",
            "Clarified: OTR + NPCI DBT bank seeding required before submission",
        ],
    },
    "CHG-2026-102": {
        "change_id": "CHG-2026-102",
        "portal": "Farmer Portal",
        "source_name": "PM-KISAN & State Crop Advisory Portal",
        "official_url": "https://pmkisan.gov.in",
        "last_checked": "05 Dec 2026",
        "summary": "e-KYC & land seeding status wording updated for installment cycle.",
        "old_version": [
            "Beneficiaries advised to complete basic profile registration before installment release.",
            "Bank account details shown without explicit Aadhaar-seeded DBT mention.",
        ],
        "new_version": [
            "Mandatory e-KYC and Aadhaar-seeded bank account active for DBT required for installment release.",
            "Land record seeding status must be verified on the portal to avoid payment hold.",
        ],
        "diff_highlights": [
            "Added: Mandatory e-KYC & Aadhaar-seeded DBT bank account rule",
            "Added: Land record seeding verification check",
        ],
    },
    "CHG-2026-103": {
        "change_id": "CHG-2026-103",
        "portal": "General Citizen Portal",
        "source_name": "Citizen Service & Grievance Notice Board",
        "official_url": "https://services.india.gov.in",
        "last_checked": "05 Dec 2026",
        "summary": "Service tracking & delayed-update escalation workflow clarified.",
        "old_version": [
            "Citizens directed only to check general notice board for updates.",
            "No direct note on handling external portals where admin updates lag behind.",
        ],
        "new_version": [
            "Citizens can check last-scanned timestamps, compare old vs. new snapshot text by Change ID, and ask grounded questions in EN / KN / HI.",
            "If an external website admin has not updated their page yet, users can verify circulars or log a follow-up request in Action Requests & Tracking.",
        ],
        "diff_highlights": [
            "Added: Change ID before/after comparison & scan timestamp transparency",
            "Added: Guidance for stale/un-updated external portal pages",
        ],
    },
}


def get_change_comparison(change_id: str | None):
    key = (change_id or "").strip().upper()
    if key in DEMO_CHANGE_RECORDS:
        return DEMO_CHANGE_RECORDS[key], False
    first_key = next(iter(DEMO_CHANGE_RECORDS))
    return DEMO_CHANGE_RECORDS[first_key], bool(key)
