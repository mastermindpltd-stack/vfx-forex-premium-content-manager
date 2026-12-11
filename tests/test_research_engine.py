from datetime import datetime, timezone

import pytest

from backend.research.models import (
    Evidence, ResearchClaim, SourceTier, VerificationStatus, parse_timestamp, verify_claim,
)
from backend.research.normalize import normalize_topic
from backend.research.topics import choose_topic, is_recent_duplicate

NOW = datetime(2026, 12, 11, 7, 0, tzinfo=timezone.utc)


def evidence(source_id, publisher, url, tier=SourceTier.SECONDARY):
    return Evidence(source_id, publisher, url, NOW, tier=tier)


def test_timestamp_requires_timezone_and_normalizes_to_utc():
    assert parse_timestamp("2026-12-11T12:30:00+05:30") == datetime(2026, 12, 11, 7, 0, tzinfo=timezone.utc)
    with pytest.raises(ValueError):
        parse_timestamp("2026-12-11T12:30:00")


def test_evidence_rejects_invalid_urls():
    with pytest.raises(ValueError):
        evidence("x", "Publisher", "javascript:alert(1)")


def test_designated_primary_source_can_verify_its_own_release():
    claim = ResearchClaim("c1", "The central bank changed its policy rate", "policy",
                         (evidence("fed", "Federal Reserve", "https://www.federalreserve.gov/", SourceTier.PRIMARY),))
    result = verify_claim(claim, authoritative_source_ids={"fed"})
    assert result.status == VerificationStatus.VERIFIED
    assert result.primary_sources


def test_two_distinct_publishers_corroborate_but_same_publisher_does_not():
    same = ResearchClaim("c2", "A market event occurred", "news", (
        evidence("wire-a", "Reuters", "https://www.reuters.com/a"),
        evidence("wire-b", "Reuters", "https://www.reuters.com/b"),
    ))
    distinct = ResearchClaim("c3", "A market event occurred", "news", (
        evidence("wire-a", "Reuters", "https://www.reuters.com/a"),
        evidence("news-b", "CNBC", "https://www.cnbc.com/b"),
    ))
    assert verify_claim(same).status == VerificationStatus.NEEDS_REVIEW
    assert verify_claim(distinct).status == VerificationStatus.VERIFIED


def test_non_supporting_evidence_does_not_verify_claim():
    item = Evidence("x", "Publisher", "https://example.com", NOW, supports_claim=False)
    result = verify_claim(ResearchClaim("c4", "Claim", "news", (item,)))
    assert result.status == VerificationStatus.UNVERIFIED


def test_topic_normalization_is_case_and_punctuation_insensitive():
    assert normalize_topic("Fed: RATE-HIKE!") == "fed rate hike"


def test_recent_duplicate_detects_topic_and_cluster_within_window():
    history = [{"topic": "Federal Reserve rate decision", "topic_cluster": "fed rate decision",
                "published_at": "2026-12-01T10:00:00Z"}]
    candidate = {"topic": "Fed rate decision update", "topic_cluster": "fed rate decision"}
    assert is_recent_duplicate(candidate, history, now=NOW)


def test_old_topic_is_not_a_recent_duplicate():
    history = [{"topic": "Old topic", "published_at": "2026-01-01T00:00:00Z"}]
    assert not is_recent_duplicate({"topic": "Old topic"}, history, now=NOW)


def test_selector_skips_unverified_and_uses_reviewed_evergreen_fallback():
    candidates = [{"topic": "Unverified breaking news", "verification_status": "unverified"}]
    fallbacks = [{"topic": "How central bank guidance affects FX", "reviewed": True}]
    chosen = choose_topic(candidates, [], fallbacks, now=NOW)
    assert chosen["selection_type"] == "reviewed_evergreen"


def test_selector_returns_none_when_no_safe_topic_exists():
    assert choose_topic([], [], [], now=NOW) is None


def test_recent_duplicate_accepts_generated_created_at_timestamp():
    history = [{"topic": "Generated content topic", "created_at": "2026-12-01T10:00:00Z"}]
    candidate = {"topic": "Generated content topic"}
    assert is_recent_duplicate(candidate, history, now=NOW)
