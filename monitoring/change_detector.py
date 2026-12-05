import difflib
import hashlib
from government_sources.scraper import normalize_text


def detect_text_diff(old_text: str, new_text: str) -> tuple[bool, str, str]:
    old_clean = normalize_text(old_text).lower()
    new_clean = normalize_text(new_text).lower()
    old_hash = hashlib.sha256(old_clean.encode("utf-8")).hexdigest()
    new_hash = hashlib.sha256(new_clean.encode("utf-8")).hexdigest()

    if not old_clean:
        return True, new_hash, "Initial baseline snapshot captured."
    if old_hash == new_hash:
        return False, new_hash, ""

    diff = list(
        difflib.unified_diff(
            old_clean.split(),
            new_clean.split(),
            fromfile="Previous",
            tofile="Updated",
            lineterm="",
            n=2,
        )
    )
    return True, new_hash, " ".join(diff[:45])[:1500]
