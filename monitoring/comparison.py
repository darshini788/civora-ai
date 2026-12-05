from ai_assistant.gemini import generate_text


def classify_and_explain_change(source_name: str, old_text: str, new_text: str, diff_text: str) -> tuple[str, str]:
    low = (new_text + " " + diff_text).lower()
    if any(k in low for k in ["income", "eligible", "eligibility", "lakh", "250000", "200000"]):
        classification = "Eligibility Change"
    elif any(k in low for k in ["deadline", "last date", "october", "september", "date"]):
        classification = "Deadline Change"
    elif any(k in low for k in ["document", "certificate", "required"]):
        classification = "Document Requirement Change"
    else:
        classification = "New Announcement / General Update"

    fallback = (
        f"[{classification}] Official information on '{source_name}' was updated. "
        f"Key detected diff: {diff_text[:260]}. Check updated eligibility limits, document counts, and submission deadlines."
    )
    prompt = (
        "You are NammaNotice's semantic policy comparison engine. "
        "Compare the Previous and Updated government text below and explain in 3 concise bullet points: "
        "(1) What rule/date/requirement changed, (2) Who benefits or is affected, (3) Recommended citizen action.\n"
        f"Source: {source_name}\nPrevious: {old_text[:1500]}\nUpdated: {new_text[:1500]}\nDiff: {diff_text[:600]}"
    )
    explanation = generate_text(prompt, fallback)
    return classification, explanation
