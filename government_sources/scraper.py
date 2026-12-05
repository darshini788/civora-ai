import re
from collections import deque
from urllib.parse import urljoin, urlparse, urldefrag

import requests
from bs4 import BeautifulSoup

SKIP_EXTENSIONS = (
    ".pdf", ".jpg", ".jpeg", ".png", ".gif", ".webp", ".svg",
    ".zip", ".rar", ".7z", ".doc", ".docx", ".xls", ".xlsx",
    ".ppt", ".pptx", ".mp3", ".mp4", ".avi", ".css", ".js", ".xml", ".json",
)


def normalize_text(raw: str) -> str:
    return re.sub(r"\s+", " ", raw or "").strip()


def _extract_soup_text_and_links(html: str, base_url: str, base_netloc: str) -> tuple[str, str, list[str]]:
    soup = BeautifulSoup(html, "html.parser")
    title = soup.title.string.strip() if soup.title and soup.title.string else base_url

    links: list[str] = []
    seen_links: set[str] = set()
    for a in soup.find_all("a", href=True):
        href = (a.get("href") or "").strip()
        if not href or href.startswith(("mailto:", "tel:", "javascript:")):
            continue
        abs_url, _ = urldefrag(urljoin(base_url, href))
        parsed = urlparse(abs_url)
        if parsed.scheme not in ("http", "https"):
            continue
        if parsed.netloc.lower() != base_netloc:
            continue
        if parsed.path.lower().endswith(SKIP_EXTENSIONS):
            continue
        if abs_url not in seen_links:
            seen_links.add(abs_url)
            links.append(abs_url)

    for tag in soup(["script", "style", "nav", "footer", "aside", "noscript"]):
        tag.decompose()
    body = normalize_text(soup.get_text(separator=" ", strip=True))
    return normalize_text(title), body, links


def fetch_and_extract(url: str, max_pages: int = 6, max_chars: int = 20000) -> tuple[str, str]:
    headers = {"User-Agent": "Mozilla/5.0 NammaNotice-GovMonitor/1.0"}
    start_url = (url or "").strip()
    start_netloc = urlparse(start_url).netloc.lower()

    queue = deque([start_url])
    visited: set[str] = set()
    root_title = start_url
    collected_sections: list[str] = []
    total_chars = 0

    while queue and len(visited) < max_pages and total_chars < max_chars:
        current_url = queue.popleft()
        if current_url in visited:
            continue
        visited.add(current_url)

        timeout = 12 if len(visited) == 1 else 7
        try:
            resp = requests.get(current_url, headers=headers, timeout=timeout)
            resp.raise_for_status()
            content_type = (resp.headers.get("Content-Type") or "").lower()
            if "html" not in content_type and len(visited) > 1:
                continue
        except Exception:
            if len(visited) == 1:
                raise
            continue

        page_title, page_body, discovered_links = _extract_soup_text_and_links(
            resp.text, current_url, start_netloc
        )
        if len(visited) == 1:
            root_title = page_title or start_url
            for link in discovered_links:
                if link not in visited and link not in queue:
                    queue.append(link)

        if page_body:
            prefix = "" if len(collected_sections) == 0 else f"[Page: {current_url}] "
            chunk = f"{prefix}{page_body}"
            remaining = max_chars - total_chars
            if remaining <= 0:
                break
            trimmed = chunk[:remaining]
            collected_sections.append(trimmed)
            total_chars += len(trimmed) + 1

    combined = normalize_text(" ".join(collected_sections))
    return root_title, combined
