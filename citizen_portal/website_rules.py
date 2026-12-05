import re


def extract_website_rules(snapshot_text: str) -> dict:
    """Parse eligibility cues, income/limit mentions, and document cues from a scanned website's text."""
    text = re.sub(r"\s+", " ", (snapshot_text or "")).strip()
    if not text:
        return {
            "has_content": False,
            "summary": "No scanned page text available yet for this website.",
            "eligibility_lines": [],
            "document_lines": [],
            "income_limit": None,
        }

    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+|\s+\|\s+", text) if len(s.strip()) > 15]

    elig_kw = ("eligib", "qualif", "income", "age", "category", "obc", "ebc", "dnt", "sc", "st", "student", "farmer", "pension", "msme", "resident", "domicile", "limit", "criteria")
    doc_kw = ("document", "certificate", "aadhaar", "pan", "id", "proof", "marksheet", "bonafide", "bank", "passbook", "land", "rtc", "fec", "upload", "copy", "required")

    elig_lines = []
    doc_lines = []
    for s in sentences:
        low = s.lower()
        if any(k in low for k in elig_kw) and len(elig_lines) < 4:
            elig_lines.append(s[:240])
        if any(k in low for k in doc_kw) and len(doc_lines) < 5:
            doc_lines.append(s[:240])

    # Extract explicit rupee/lakh number if mentioned near eligibility/income
    income_limit = None
    m_lakh = re.search(r"(?:income|limit|cap|within|below|up to)[^\n.]{0,50}?(\d+(?:\.\d+)?)\s*(?:lakh|lakhs|lac)", text, re.IGNORECASE)
    if m_lakh:
        income_limit = int(float(m_lakh.group(1)) * 100000)

    return {
        "has_content": True,
        "summary": sentences[0][:260] if sentences else text[:260],
        "eligibility_lines": elig_lines,
        "document_lines": doc_lines,
        "income_limit": income_limit,
    }


def evaluate_against_website(snapshot_text: str, user_income: int, extra_info: str = "") -> dict:
    rules = extract_website_rules(snapshot_text)
    if not rules["has_content"]:
        return {
            "eligible": None,
            "message": "No scanned website content found yet. Scan the uploaded website first to check eligibility against its text.",
            "rules": rules,
        }

    cap = rules["income_limit"]
    if cap is not None:
        ok = user_income <= cap
        return {
            "eligible": ok,
            "message": (
                f"Based on scanned website text (detected limit ₹{cap:,}), your entered amount ₹{user_income:,} "
                f"{'is within' if ok else 'exceeds'} that limit."
            ),
            "rules": rules,
        }

    matched_hints = []
    q_words = [w.lower() for w in re.findall(r"[a-zA-Z0-9]+", extra_info) if len(w) > 2]
    for line in rules["eligibility_lines"]:
        if any(w in line.lower() for w in q_words):
            matched_hints.append(line)

    return {
        "eligible": None,
        "message": (
            "No single numeric income cap was found in the scanned website text; review the website's own "
            "eligibility lines below and verify on the official site."
        ),
        "matched_hints": matched_hints,
        "rules": rules,
    }
