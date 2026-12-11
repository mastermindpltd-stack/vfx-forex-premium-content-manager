"""Normalization helpers for research records and duplicate detection."""
from __future__ import annotations

import re
import unicodedata


def normalize_topic(value: str) -> str:
    text = unicodedata.normalize("NFKC", value).casefold()
    text = re.sub(r"[^\\w\\s]", " ", text)
    return " ".join(text.split())


def topic_cluster(value: str) -> str:
    """Conservative normalized cluster key; editorial review can override it."""
    return normalize_topic(value)
