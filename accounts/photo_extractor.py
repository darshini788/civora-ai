import io
import json
import os
import re
from PIL import Image


BASE_EXTRACTION_PROMPT = """
Inspect the attached citizen photo(s) or document image(s) (with their photo names/labels if provided, such as ID cards, certificates, forms, income/education records, address proofs, or profile photos).
Extract any clearly visible fields and return ONLY valid JSON with these exact keys (use empty string "" or null if not clearly visible):
{
  "full_name": "",
  "email": "",
  "phone": "",
  "gender": "",
  "dob": "",
  "address": "",
  "state": "",
  "district": "",
  "pincode": "",
  "role": "",
  "family_income": null,
  "education": "",
  "category": ""
}
"""

CANDIDATE_MODELS = (
    "gemini-3.5-flash-lite",
    "gemini-2.5-flash",
)


def _load_pil_images(uploaded_files):
    images = []
    for f in uploaded_files or []:
        try:
            pos = f.tell() if hasattr(f, "tell") else None
            if hasattr(f, "seek"):
                f.seek(0)
            data = f.read()
            if pos is not None and hasattr(f, "seek"):
                f.seek(pos)
            if not data:
                continue
            img = Image.open(io.BytesIO(data))
            img.load()
            if img.mode not in ("RGB", "L"):
                img = img.convert("RGB")
            images.append(img)
        except Exception:
            continue
    return images


def extract_profile_data_from_files(uploaded_files, file_labels=None):
    """
    Uses Gemini multimodal vision when GEMINI_API_KEY is available to read
    text/details from uploaded photos (with optional photo names/labels) and
    return a dict of extracted fields. Safely returns {} if unavailable.
    """
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        return {}

    images = _load_pil_images(uploaded_files)
    if not images:
        return {}

    prompt = BASE_EXTRACTION_PROMPT
    if file_labels:
        clean_labels = [str(lbl).strip() for lbl in file_labels if str(lbl).strip()]
        if clean_labels:
            prompt = f"Photo names/labels provided by user: {', '.join(clean_labels)}.\n{BASE_EXTRACTION_PROMPT}"

    try:
        from google import genai

        client = genai.Client(api_key=api_key)
        contents = [*images, prompt]

        response = None
        for model_name in CANDIDATE_MODELS:
            try:
                response = client.models.generate_content(
                    model=model_name,
                    contents=contents,
                )
                break
            except Exception as model_err:
                if "404" in str(model_err) or "NOT_FOUND" in str(model_err):
                    continue
                raise

        if response is None:
            return {}

        raw_text = (getattr(response, "text", "") or "").strip()
        if not raw_text:
            return {}

        cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw_text, flags=re.IGNORECASE | re.MULTILINE).strip()
        parsed = json.loads(cleaned)
        if isinstance(parsed, dict):
            return parsed
    except Exception as exc:
        print("Photo extraction error:", exc)
        return {}

    return {}


def fill_missing_fields_from_extracted(target_obj, extracted, field_names):
    """
    Populates only empty/missing attributes on target_obj using extracted data.
    Never overwrites values already provided by the user.
    """
    if not extracted:
        return []

    filled = []
    for field in field_names:
        if field not in extracted:
            continue
        val = extracted[field]
        if val is None:
            continue

        current = getattr(target_obj, field, None)
        is_missing = current is None or (isinstance(current, str) and not current.strip())
        if not is_missing:
            continue

        if field == "family_income":
            try:
                digits = re.sub(r"[^\d.]", "", str(val))
                if digits:
                    setattr(target_obj, field, int(float(digits)))
                    filled.append(field)
            except Exception:
                continue
        else:
            text_val = str(val).strip()
            if text_val:
                setattr(target_obj, field, text_val)
                filled.append(field)

    return filled
