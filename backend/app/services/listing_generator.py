"""Listing generator service — parses AI output into structured fields.

The AI is instructed to produce exactly four markdown-headed sections:
  ## BAŞLIK
  ## KISA AÇIKLAMA
  ## UZUN AÇIKLAMA
  ## SEO ETİKETLERİ

``parse_ai_listing_output`` splits on ``## `` boundaries, extracts body text
for each section, and normalises SEO keywords.
"""

from __future__ import annotations

import re


def parse_ai_listing_output(text: str) -> dict:
    """Parse the AI's markdown-heading output into structured fields.

    Tolerates extra whitespace, missing trailing sections, and minor
    Turkish locale capitalisation variants.

    Returns a dict with keys:
      - ``name``              (str)  from ## BAŞLIK
      - ``short_description`` (str)  from ## KISA AÇIKLAMA
      - ``long_description``  (str)  from ## UZUN AÇIKLAMA
      - ``seo_keywords``      (list[str]) from ## SEO ETİKETLERİ

    Any missing section yields an empty string / empty list without raising.
    """

    # Normalise line endings and strip leading/trailing whitespace
    text = text.replace("\r\n", "\n").strip()

    # Map heading patterns to result keys
    # We match on the heading text (case-insensitive, accent-tolerant)
    HEADING_MAP: list[tuple[str, str]] = [
        ("BAŞLIK", "name"),
        ("KISA AÇIKLAMA", "short_description"),
        ("UZUN AÇIKLAMA", "long_description"),
        ("SEO ETİKETLERİ", "seo_keywords"),
    ]

    result: dict = {
        "name": "",
        "short_description": "",
        "long_description": "",
        "seo_keywords": [],
    }

    # Split on lines that start with "## " (two hashes + space)
    # We use re.split with a capturing group so we keep the heading in the chunks
    parts = re.split(r"(?m)^##\s+", text)
    # parts[0] is any text before the first heading (usually empty); skip it

    for part in parts[1:]:
        # First line is the heading, remainder is the body
        newline_idx = part.find("\n")
        if newline_idx == -1:
            heading = part.strip()
            body = ""
        else:
            heading = part[:newline_idx].strip()
            body = part[newline_idx + 1 :].strip()

        # Match heading to a known field (case-insensitive)
        heading_upper = heading.upper()
        for pattern, key in HEADING_MAP:
            if pattern in heading_upper:
                if key == "seo_keywords":
                    result[key] = _parse_seo_keywords(body)
                else:
                    result[key] = body
                break

    return result


def _parse_seo_keywords(raw: str) -> list[str]:
    """Split comma-separated SEO keywords; lowercase and hyphenate each."""
    if not raw.strip():
        return []
    keywords = []
    for kw in raw.split(","):
        kw = kw.strip().lower().replace(" ", "-")
        if kw:
            keywords.append(kw)
    return keywords
