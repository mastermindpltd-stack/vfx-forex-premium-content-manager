"""Editorial topic selection with a configurable duplicate lookback."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Iterable

from .models import parse_timestamp
from .normalize import normalize_topic, topic_cluster


def is_recent_duplicate(
    candidate: dict[str, Any],
    history: Iterable[dict[str, Any]],
    *,
    now: datetime | None = None,
    lookback_days: int = 45,
) -> bool:
    current = parse_timestamp(now or datetime.now(timezone.utc))
    cutoff = current - timedelta(days=lookback_days)
    candidate_topic = normalize_topic(str(candidate.get("topic", "")))
    candidate_cluster = str(candidate.get("topic_cluster") or topic_cluster(candidate_topic))
    for item in history:
        try:
            timestamp = item.get("created_at") or item.get("published_at")
            created = parse_timestamp(str(timestamp))
        except (KeyError, TypeError, ValueError):
            continue
        if created < cutoff or created > current:
            continue
        old_topic = normalize_topic(str(item.get("topic", "")))
        old_cluster = str(item.get("topic_cluster") or topic_cluster(old_topic))
        if candidate_topic and candidate_topic == old_topic:
            return True
        if candidate_cluster and candidate_cluster == old_cluster:
            return True
    return False


def choose_topic(
    candidates: Iterable[dict[str, Any]],
    history: Iterable[dict[str, Any]],
    evergreen_fallbacks: Iterable[dict[str, Any]],
    *,
    now: datetime | None = None,
    lookback_days: int = 45,
) -> dict[str, Any] | None:
    history_items = list(history)
    for candidate in candidates:
        if candidate.get("verification_status") != "verified":
            continue
        if not is_recent_duplicate(candidate, history_items, now=now, lookback_days=lookback_days):
            return {**candidate, "topic_cluster": candidate.get("topic_cluster") or topic_cluster(candidate["topic"]),
                    "selection_type": "verified_research"}
    for fallback in evergreen_fallbacks:
        if fallback.get("reviewed") is not True:
            continue
        if not is_recent_duplicate(fallback, history_items, now=now, lookback_days=lookback_days):
            return {**fallback, "topic_cluster": fallback.get("topic_cluster") or topic_cluster(fallback["topic"]),
                    "selection_type": "reviewed_evergreen"}
    return None
