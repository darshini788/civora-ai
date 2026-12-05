import os
import re
import json
import urllib.parse
import urllib.request
from government_sources.models import GovernmentSource, WebsiteSnapshot
from schemes.models import Scheme

try:
    from deep_translator import GoogleTranslator as _DeepTranslator
except Exception:
    _DeepTranslator = None

STOPWORDS = {
    "the", "is", "are", "for", "and", "of", "to", "in", "on", "a", "an",
    "what", "how", "can", "i", "me", "my", "give", "tell", "about", "please",
    "info", "information", "complete", "full", "details", "all", "get", "show",
    "this", "that", "it", "will", "do", "does", "there", "any",
}

NOISE_MARKERS = (
    "resize text", "dark contrast", "light contrast", "invert saturation",
    "highlight links", "unhighlight links", "hide images", "show images",
    "accessibility controls", "please select language", "skip to main content",
    "screen reader access", "sitemap", "copyright ©",
)

_PROTECT_RE = re.compile(
    r"(https?://\S+|₹[\d,]+|\b\d{1,2}[-/]\d{1,2}[-/]\d{2,4}\b|\b\d{4}[-–]\d{2,4}\b|\b(?:OTR|DBT|NPCI|NSP|PDF|PM-USP|CSSS|OBC|EBC|DNT|SC|ST|ID|OTP|URL)\b)"
)

SOURCE_FRESHNESS_NOTE = (
    "Note: Answers reflect what is published on indexed sources; if an external website's admin "
    "has not updated their page yet, verify official notices or draft a follow-up request."
)


def _clean_page_text(raw: str) -> str:
    if not raw:
        return ""
    cleaned = re.sub(r"\s+", " ", raw).strip()
    low = cleaned.lower()
    for marker in NOISE_MARKERS:
        idx = low.find(marker)
        if idx != -1:
            end_idx = min(len(cleaned), idx + 220)
            cleaned = (cleaned[:idx] + " " + cleaned[end_idx:]).strip()
            low = cleaned.lower()
    return re.sub(r"\s+", " ", cleaned)


def _tokenize(text: str) -> list[str]:
    words = re.findall(r"[a-zA-Z0-9\u0C80-\u0CFF\u0900-\u097F]+", text.lower())
    return [w for w in words if len(w) > 2 and w not in STOPWORDS]


def _all_snapshots_with_sources():
    rows = []
    for src in GovernmentSource.objects.all().order_by("-id"):
        snaps = list(WebsiteSnapshot.objects.filter(source=src).order_by("-captured_at"))
        combined_text = " ".join(
            _clean_page_text(s.extracted_text) for s in snaps if s.extracted_text
        )
        rows.append((src, snaps[0] if snaps else None, combined_text))
    return rows


def _find_matching_sentences(question: str, snap_rows: list, keywords: list[str] = None, limit: int = 4) -> list[str]:
    q_tokens = set(_tokenize(question))
    extra_kw = [k.lower() for k in (keywords or [])]
    scored = []

    for src, _, text in snap_rows:
        if not text:
            continue
        sentences = re.split(r"(?<=[.!?])\s+|\s+\|\s+", text)
        for sent in sentences:
            s = sent.strip()
            if len(s) < 18 or len(s) > 320:
                continue
            s_low = s.lower()
            if any(nm in s_low for nm in NOISE_MARKERS):
                continue
            token_hits = sum(1 for t in q_tokens if t in s_low)
            kw_hits = sum(1 for kw in extra_kw if kw in s_low)
            score = token_hits + (kw_hits * 2)
            if score > 0:
                scored.append((score, f"{src.name}: {s}"))

    scored.sort(key=lambda x: x[0], reverse=True)
    out = []
    seen = set()
    for _, line in scored:
        if line not in seen:
            seen.add(line)
            out.append(line)
        if len(out) >= limit:
            break
    return out


def _gather_context(question: str, source_id: int = None):
    tokens = _tokenize(question)
    sources_out = []
    context_blocks = []

    if source_id:
        try:
            specific_source = GovernmentSource.objects.get(id=source_id)
            snap_rows = []
            snaps = list(WebsiteSnapshot.objects.filter(source=specific_source).order_by("-captured_at"))
            combined_text = " ".join(_clean_page_text(s.extracted_text) for s in snaps if s.extracted_text)
            snap_rows.append((specific_source, snaps[0] if snaps else None, combined_text))
            schemes = list(Scheme.objects.filter(official_url=specific_source.url))
        except Exception:
            snap_rows = _all_snapshots_with_sources()
            schemes = list(Scheme.objects.all())
    else:
        snap_rows = _all_snapshots_with_sources()
        schemes = list(Scheme.objects.all())

    def score_blob(blob: str) -> int:
        b = blob.lower()
        return sum(1 for t in tokens if t in b)

    ranked_schemes = sorted(
        schemes,
        key=lambda s: score_blob(f"{s.title} {s.department} {s.target_group} {s.description}"),
        reverse=True,
    )
    matched_schemes = [
        s for s in ranked_schemes
        if score_blob(f"{s.title} {s.department} {s.target_group} {s.description}") > 0
    ] or ranked_schemes

    for s in matched_schemes[:4]:
        sources_out.append({"title": s.title, "department": s.department, "url": s.official_url})
        context_blocks.append(
            f"[SCHEME] Title: {s.title} | Department: {s.department} | Group: {s.target_group} | "
            f"Max Income: Rs.{s.max_income} | Education: {s.allowed_education} | "
            f"Categories: {getattr(s, 'allowed_categories', 'All')} | "
            f"Required Docs: {s.required_documents} | Deadline: {s.deadline} | "
            f"URL: {s.official_url} | Details: {s.description}"
        )

    def row_score(item):
        src, _, clean_txt = item
        base = f"{src.name} {src.department} {src.target_group} {src.url}"
        name_hits = sum(1 for t in tokens if t in base.lower()) * 3
        body_hits = score_blob(clean_txt[:3000])
        return name_hits + body_hits

    scored_rows = [(row_score(item), item) for item in snap_rows]
    positive_rows = [item for sc, item in sorted(scored_rows, key=lambda x: x[0], reverse=True) if sc > 0]
    ranked_rows = positive_rows[:2] if positive_rows else [item for _, item in scored_rows[:2]]
    
    for src, _, clean_txt in ranked_rows:
        sources_out.append({"title": src.name, "department": src.department, "url": src.url})
        context_blocks.append(
            f"[INDEXED PAGE] Name: {src.name} | Department: {src.department} | "
            f"Group: {src.target_group} | URL: {src.url} | Content: {clean_txt[:2200]}"
        )

    return matched_schemes, snap_rows, sources_out, "\n\n".join(context_blocks)



def _google_web_translate(text: str, target: str) -> str:
    if not text.strip():
        return text
    try:
        q = urllib.parse.quote(text[:3500])
        url = (
            f"https://translate.googleapis.com/translate_a/single"
            f"?client=gtx&sl=en&tl={target}&dt=t&q={q}"
        )
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=8) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
            parts = [seg[0] for seg in payload[0] if seg and seg[0]]
            joined = "".join(parts).strip()
            if joined:
                return joined
    except Exception:
        pass
    return text


def _translate_text(text: str, lang: str) -> str:
    if lang not in ("kn", "hi") or not text or not text.strip():
        return text

    cleaned_src = re.sub(r"\bdents is now open\b", "Students are now open", text, flags=re.IGNORECASE)
    cleaned_src = re.sub(r"\bNSP\.means\b", "on NSP means", cleaned_src, flags=re.IGNORECASE)

    protected = {}

    def _stash(match):
        token = f"XTOKEN{len(protected)}X"
        protected[token] = match.group(0)
        return token

    masked = _PROTECT_RE.sub(_stash, cleaned_src).replace('"', "")

    translated = ""
    if _DeepTranslator is not None:
        try:
            res = _DeepTranslator(source="en", target=lang).translate(masked[:3500])
            if res and res.strip():
                translated = res.strip()
        except Exception:
            translated = ""

    if not translated or translated.strip() == masked.strip():
        g_res = _google_web_translate(masked, lang)
        if g_res and g_res.strip():
            translated = g_res.strip()

    out = translated or masked
    for token, val in protected.items():
        out = re.sub(rf"\b{re.escape(token)}\b", val, out, flags=re.IGNORECASE)
        out = out.replace(token, val).replace(token.lower(), val)

    out = re.sub(r"\s+([.,:;!?])", r"\1", out)
    return out.strip()


def _intent_grounded_answer(question: str, schemes: list, snap_rows: list, lang: str = "en") -> str:
    q = question.lower().strip()
    q_toks = set(_tokenize(question))
    best_src_row = None
    best_src_score = -1
    for row in snap_rows:
        src_obj, _, s_txt = row
        hay = f"{src_obj.name} {src_obj.department} {src_obj.url} {s_txt[:1500]}".lower()
        sc = sum(1 for t in q_toks if t in hay)
        if sc > best_src_score:
            best_src_score = sc
            best_src_row = row

    top_src = best_src_row[0] if (best_src_row and best_src_score > 0) else (snap_rows[0][0] if snap_rows else None)
    top_snap_text = best_src_row[2] if (best_src_row and best_src_score > 0) else (snap_rows[0][2] if snap_rows else "")

    primary_name = (
        top_src.name if top_src
        else (schemes[0].title if schemes else "No Website Indexed Yet")
    )
    primary_dept = (
        top_src.department if top_src
        else (schemes[0].department if schemes else "Check Official Website")
    )
    primary_url = (
        top_src.url if top_src
        else (schemes[0].official_url if schemes else "")
    )
    matched_scheme = None
    if top_src and best_src_score > 0:
        for sc_obj in schemes:
            if (sc_obj.official_url and sc_obj.official_url == top_src.url) or (
                sc_obj.title.lower() in top_src.name.lower() or top_src.name.lower() in sc_obj.title.lower()
            ):
                matched_scheme = sc_obj
                break
    elif schemes and not snap_rows:
        matched_scheme = schemes[0]

    max_inc = f"₹{matched_scheme.max_income:,}" if (matched_scheme and getattr(matched_scheme, "max_income", None)) else "Not listed in this website's indexed snapshot"
    edu_req = matched_scheme.allowed_education if (matched_scheme and getattr(matched_scheme, "allowed_education", None)) else "Not listed in this website's indexed snapshot"
    deadline_str = matched_scheme.deadline if (matched_scheme and getattr(matched_scheme, "deadline", None)) else "Not listed in this website's indexed snapshot"

    if top_src and best_src_score > 0:
        target_rows = [(top_src, None, top_snap_text)]
    elif any(k in q for k in ("kisan", "farmer", "agri", "agriculture", "crop")):
        farmer_rows = [r for r in snap_rows if any(w in f"{r[0].name} {r[0].department} {r[0].url} {r[0].target_group}".lower() for w in ("kisan", "farmer", "agri", "agriculture"))]
        target_rows = farmer_rows if farmer_rows else []
    elif any(k in q for k in ("student", "scholarship", "yasasvi", "nsp", "matric")):
        stud_rows = [r for r in snap_rows if any(w in f"{r[0].name} {r[0].department} {r[0].url} {r[0].target_group}".lower() for w in ("student", "scholarship", "yasasvi", "nsp"))]
        target_rows = stud_rows if stud_rows else []
    else:
        target_rows = [(top_src, None, top_snap_text)] if top_src else []
    date_matches = _find_matching_sentences(
        question, target_rows,
        keywords=["last date", "deadline", "date", "open", "closing", "academic year", "2026", "2027", "30-11"],
        limit=3,
    )
    fee_matches = _find_matching_sentences(
        question, target_rows,
        keywords=["fee", "fees", "charge", "charges", "payment", "cost", "free"],
        limit=3,
    )
    elig_matches = _find_matching_sentences(
        question, target_rows,
        keywords=["eligible", "eligibility", "income", "obc", "ebc", "dnt", "sc", "st", "student", "post-matric"],
        limit=3,
    )
    doc_matches = _find_matching_sentences(
        question, target_rows,
        keywords=["document", "certificate", "aadhaar", "otr", "bonafide", "marksheet", "bank"],
        limit=3,
    )
    general_matches = _find_matching_sentences(question, target_rows, limit=4)

    is_complete = any(k in q for k in ("complete info", "complete information", "full info", "full details", "all details", "everything", "overview", "ಪೂರ್ಣ", "ಸಂಪೂರ್ಣ", "पूरी", "संपूर्ण"))
    is_fee = any(k in q for k in ("fee", "fees", "charge", "pay", "cost", "free", "ಶುಲ್ಕ", "शुल्क"))
    is_when_apply = "when" in q and any(k in q for k in ("apply", "open", "start", "register", "ಅರ್ಜಿ", "आवेदन"))
    is_date = ("deadline" in q or "last date" in q or "date" in q or "ದಿನಾಂಕ" in q or "तिथि" in q) and not is_when_apply
    is_elig = any(k in q for k in ("eligib", "who can", "qualif", "income", "criteria", "category", "marks", "age", "ಅರ್ಹತೆ", "पात्रता"))
    is_docs = any(k in q for k in ("doc", "certificate", "proof", "upload", "aadhaar", "paper", "ದಾಖಲೆ", "दस्तावेज़"))
    is_apply = any(k in q for k in ("how to", "apply", "step", "process", "register", "otr", "login", "form", "ಅರ್ಜಿ", "आवेदन"))

    if is_fee:
        lines = [f"Application Fee Details — {primary_name}:"]
        if fee_matches:
            lines.extend(f"• {m}" for m in fee_matches)
        else:
            lines.append("• No application fee is mentioned in the indexed portal content (verify on the official portal).")
        lines.append(f"• Official Portal: {primary_url}")
        lines.append(f"• {SOURCE_FRESHNESS_NOTE}")
    elif is_when_apply or is_date:
        lines = [f"Application Dates & Deadline — {primary_name}:"]
        if date_matches:
            lines.extend(f"• {m}" for m in date_matches)
        else:
            lines.append(f"• Recorded Deadline / Cycle: {deadline_str}")
        lines.append("• When & How to Apply: Complete OTR (One-Time Registration) first and submit your online application before the listed closing date.")
        lines.append(f"• Official Portal: {primary_url}")
        lines.append(f"• {SOURCE_FRESHNESS_NOTE}")
    elif is_complete and not is_elig:
        lines = [
            f"Indexed Source Overview — {primary_name}:",
            f"1. Department: {primary_dept}",
            f"2. Official Website: {primary_url or 'Not listed'}",
        ]
        if general_matches:
            lines.append("3. Indexed Details from Scanned Page:")
            lines.extend(f"   • {m}" for m in general_matches[:3])
        elif matched_scheme:
            lines.append(f"3. Recorded Criteria: Income limit: {max_inc} | Eligibility note: {edu_req} | Deadline: {deadline_str}")
        else:
            fallback_bits = []
            try:
                from government_sources.models import GovernmentSource, DemoGovNotice
                src_obj = GovernmentSource.objects.filter(pk=int(str(source_id))).first() if source_id and str(source_id).isdigit() else None
                if not src_obj and primary_name:
                    src_obj = GovernmentSource.objects.filter(name__iexact=primary_name).first()
                if src_obj:
                    snap = src_obj.snapshots.filter(is_published=True).order_by("-captured_at").first()
                    if snap and snap.extracted_text:
                        cleaned_snap = " ".join(str(snap.extracted_text).split())[:360]
                        fallback_bits.append(f"Latest Scanned Content: {cleaned_snap}")
                notice = DemoGovNotice.objects.order_by("-updated_at").first()
                if notice and ("yasasvi" in (primary_name or "").lower() or "scholarship" in (primary_name or "").lower() or (src_obj and (src_obj.target_group or "").lower() == "student")):
                    fallback_bits.append(
                        f"Scheme Notice ({notice.scheme_title}): Income limit ₹{notice.income_limit:,}, "
                        f"Required documents: {notice.required_documents}, Deadline: {notice.deadline_text}, "
                        f"Education: {notice.allowed_education}. {notice.extra_note}"
                    )
            except Exception:
                pass
            if fallback_bits:
                lines.append("3. Indexed Details: " + " | ".join(fallback_bits))
            else:
                lines.append(f"3. Indexed Details: Official portal for {primary_name} ({primary_url or 'check official portal'}).")
        if doc_matches:
            lines.append("4. Documents Mentioned on Source:")
            lines.extend(f"   • {m}" for m in doc_matches[:2])
        if date_matches:
            lines.append(f"5. Dates / Notices Mentioned: {date_matches[0]}")
        lines.append(f"• {SOURCE_FRESHNESS_NOTE}")
    elif is_elig:
        lines = [
            f"Eligibility Criteria — {primary_name}:",
            f"• Annual Family Income Cap: {max_inc if str(max_inc).startswith("Not listed") else f"Up to {max_inc}"}.",
            f"• Education Requirement: {edu_req}.",
        ]
        if elig_matches:
            lines.extend(f"• {m}" for m in elig_matches[:2])
        lines.append(f"• Official Portal: {primary_url}")
        lines.append(f"• {SOURCE_FRESHNESS_NOTE}")
    elif is_docs:
        lines = [f"Required Documents — {primary_name}:"]
        if doc_matches:
            lines.extend(f"• {m}" for m in doc_matches[:2])
        lines.extend([
            "• Aadhaar Card (linked to mobile & NPCI DBT bank account)",
            "• Income Certificate, Category Certificate, Previous Marksheet & Bonafide Certificate",
            f"• Official Portal: {primary_url}",
            f"• {SOURCE_FRESHNESS_NOTE}",
        ])
    elif is_apply:
        lines = [f"Procedure / How to Apply (from Indexed Source) — {primary_name}:"]
        proc_matches = _find_matching_sentences(
            question, target_rows,
            keywords=["apply", "application", "register", "registration", "step", "procedure", "process", "submit", "portal", "login"],
            limit=3,
        )
        if proc_matches:
            lines.extend(f"• {m}" for m in proc_matches)
        else:
            lines.append("• No step-by-step application procedure was found in this website's scanned snapshot.")
        if primary_url:
            lines.append(f"• Official Website: {primary_url}")
        lines.append(f"• {SOURCE_FRESHNESS_NOTE}")
    else:
        lines = [f"Answer for '{question}' ({primary_name}):"]
        if general_matches:
            lines.extend(f"• {m}" for m in general_matches)
        else:
            lines.append(f"• {primary_name} ({primary_dept}) — Income up to {max_inc}, Education: {edu_req}.")
        lines.append(f"• Official Portal: {primary_url}")
        lines.append(f"• {SOURCE_FRESHNESS_NOTE}")

    if lang in ("kn", "hi"):
        translated_lines = []
        for ln in lines:
            if not ln.strip():
                translated_lines.append("")
                continue
            prefix = "• " if ln.startswith("• ") else ""
            body = ln[2:].strip() if prefix else ln.strip()
            translated_lines.append(prefix + _translate_text(body, lang))
        return "\n".join(translated_lines)

    return "\n".join(lines)


def answer_citizen_question(question: str, lang: str = "en", source_id: int = None) -> dict:
    schemes, snap_rows, sources_out, context_str = _gather_context(question, source_id=source_id)
    api_key = (
        os.environ.get("GEMINI_API_KEY")
        or os.environ.get("GOOGLE_API_KEY")
        or ""
    ).strip()

    if api_key and not api_key.startswith("your-") and len(api_key) > 20:
        lang_rule = {
            "kn": "Write the ENTIRE response in Kannada script (ಕನ್ನಡ). Keep numbers, URLs, and acronyms like OTR, DBT, NPCI, PDF in English.",
            "hi": "Write the ENTIRE response in Hindi Devanagari script (हिंदी). Keep numbers, URLs, and acronyms like OTR, DBT, NPCI, PDF in English.",
        }.get(lang, "Write the response in clear English.")

        prompt = (
            "You are NammaNotice AI, a source-grounded assistant for official websites and public schemes.\n"
            f"Language Rule: {lang_rule}\n"
            "Answer the user's EXACT question using ONLY the retrieved sources below.\n"
            "Ignore UI accessibility controls or navigation noise.\n\n"
            f"RETRIEVED OFFICIAL SOURCES:\n{context_str or 'No sources indexed yet.'}\n\n"
            f"USER QUESTION: {question}"
        )
        payload = json.dumps({
            "contents": [{"parts": [{"text": prompt}]}]
        }).encode("utf-8")

        for model_name in ("gemini-2.5-flash", "gemini-flash-latest", "gemini-2.0-flash"):
            endpoint = (
                f"https://generativelanguage.googleapis.com/v1beta/models/"
                f"{model_name}:generateContent?key={api_key}"
            )
            req = urllib.request.Request(
                endpoint,
                data=payload,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            try:
                with urllib.request.urlopen(req, timeout=15) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
                    answer_text = data["candidates"][0]["content"]["parts"][0]["text"].strip()
                    return {
                        "answer": answer_text,
                        "sources": sources_out,
                        "engine": f"{model_name} (Source-Grounded RAG)",
                    }
            except Exception:
                continue

    fallback = _intent_grounded_answer(question, schemes, snap_rows, lang=lang)
    return {
        "answer": fallback,
        "sources": sources_out,
        "engine": "Grounded Intent Engine (All Indexed Sources)",
    }
