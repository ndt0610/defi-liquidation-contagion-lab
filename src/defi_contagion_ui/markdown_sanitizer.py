"""Make project Markdown safe for rendering in a Streamlit web page."""

from __future__ import annotations

import re
from urllib.parse import urlparse

from .labels_vi import FIELDS

LINK = re.compile(r"(!?)\[([^\]]*)\]\(([^)]+)\)")


def sanitize_markdown(source: str) -> str:
    """Retain HTTPS links; replace file/relative/HTTP links and images with text."""

    def replace(match: re.Match[str]) -> str:
        image, label, target = match.groups()
        parsed = urlparse(target.strip())
        if not image and parsed.scheme == "https" and parsed.netloc and not parsed.username and not parsed.password:
            return match.group(0)
        return (label or "Tệp minh họa").replace("_", " ")

    cleaned = LINK.sub(replace, source)
    # Raw HTML file links are outside our document set, but remove them if added later.
    cleaned = re.sub(r"<a\s+[^>]*href\s*=\s*['\"](?!https://)[^'\"]+['\"][^>]*>(.*?)</a>", r"\1", cleaned, flags=re.I | re.S)
    cleaned = re.sub(r"\b[a-z]+(?:_[a-z0-9]+)+\b", lambda match: FIELDS.get(match.group(), match.group().replace("_", " ")), cleaned)
    return cleaned
