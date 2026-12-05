def match_department(problem_text: str, scheme_name: str) -> tuple[str, str, str, str]:
    low = (problem_text + " " + scheme_name).lower()

    if any(k in low for k in ["yasasvi", "scholarship", "nsp", "payment", "credited", "disburse", "delay", "money", "amount"]):
        return (
            "National Scholarship Portal / Scholarship Grievance Desk",
            "Official Portal Handoff (User Submits on Portal)",
            f"Scholarship Grievance / Status Request — {scheme_name}",
            "https://scholarships.gov.in/",
        )
    if any(k in low for k in ["kisan", "farmer", "crop", "agri", "subsidy"]):
        return (
            "PM-KISAN / Agriculture Grievance Portal",
            "Official Portal Handoff (User Submits on Portal)",
            f"Farmer Scheme Request — {scheme_name}",
            "https://pmkisan.gov.in/",
        )
    if any(k in low for k in ["pension", "jeevan", "pramaan", "senior"]):
        return (
            "Pensioners' Grievance / CPENGRAMS Portal",
            "Official Portal Handoff (User Submits on Portal)",
            f"Pensioner Request — {scheme_name}",
            "https://pgportal.gov.in/",
        )
    if any(k in low for k in ["udyam", "msme", "mudra", "business"]):
        return (
            "MSME / Public Grievance Portal (CPGRAMS)",
            "Official Portal Handoff (User Submits on Portal)",
            f"MSME Service Request — {scheme_name}",
            "https://pgportal.gov.in/",
        )
    return (
        "Centralised Public Grievance Redress & Monitoring System (CPGRAMS)",
        "Official Portal Handoff (User Submits on Portal)",
        f"Citizen Grievance Request — {scheme_name}",
        "https://pgportal.gov.in/",
    )
