def check_eligibility(user_profile: dict, scheme) -> dict:
    allowed_edu = [e.strip().lower() for e in scheme.allowed_education.split(",")]
    allowed_cat = [c.strip().lower() for c in scheme.allowed_categories.split(",")]

    results = {
        "income": user_profile["family_income"] <= scheme.max_income,
        "education": user_profile["education"].strip().lower() in allowed_edu,
        "category": user_profile["category"].strip().lower() in allowed_cat,
    }
    if all(results.values()):
        status = "Potentially Eligible"
    elif not results["income"]:
        status = "Income Condition Not Satisfied"
    else:
        status = "Some Conditions Need Verification"

    return {
        "status": status,
        "conditions": results,
        "disclaimer": "Deterministic pre-check only. Final eligibility is determined by the issuing government authority.",
    }
