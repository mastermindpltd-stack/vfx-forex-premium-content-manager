"""Typed research records with explicit source provenance."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import StrEnum
from typing import Iterable
from urllib.parse import urlparse


class SourceTier(StrEnum):
    PRIMARY = "primary"
    SECONDARY = "secondary"
    CALENDAR = "calendar"


class VerificationStatus(StrEnum):
    VERIFIED = "verified"
    NEEDS_REVIEW = "needs_review"
    UNVERIFIED = "unverified"


def parse_timestamp(value: str | datetime) -> datetime:
    """Parse an ISO-8601 timestamp and reject timezone-naive values."""
    parsed = value if isinstance(value, datetime) else datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("Timestamp must include a timezone offset")
    return parsed.astimezone(timezone.utc)


def validate_http_url(value: str) -> str:
    parsed = urlparse(value)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError("Evidence URL must be an absolute HTTP(S) URL")
    return value


@dataclass(frozen=True, slots=True)
class Evidence:
    source_id: str
    publisher: str
    url: str
    published_at: datetime
    supports_claim: bool = True
    tier: SourceTier = SourceTier.SECONDARY
    event_at: datetime | None = None
    note: str = ""

    def __post_init__(self) -> None:
        if not self.source_id.strip() or not self.publisher.strip():
            raise ValueError("Evidence requires source_id and publisher")
        validate_http_url(self.url)
        object.__setattr__(self, "published_at", parse_timestamp(self.published_at))
        if self.event_at is not None:
            object.__setattr__(self, "event_at", parse_timestamp(self.event_at))


@dataclass(frozen=True, slots=True)
class ResearchClaim:
    claim_id: str
    text: str
    claim_type: str
    evidence: tuple[Evidence, ...] = field(default_factory=tuple)

    def __post_init__(self) -> None:
        if not self.claim_id.strip() or not self.text.strip():
            raise ValueError("A claim requires a stable ID and non-empty text")


@dataclass(frozen=True, slots=True)
class ClaimVerification:
    claim_id: str
    status: VerificationStatus
    supporting_publishers: tuple[str, ...]
    primary_sources: tuple[str, ...]
    reason: str


def verify_claim(
    claim: ResearchClaim,
    *,
    authoritative_source_ids: Iterable[str] = (),
    minimum_independent_publishers: int = 2,
) -> ClaimVerification:
    """Verify with an authoritative primary source or independent publishers.

    A primary source is authoritative only when explicitly supplied for this claim,
    preventing (for example) a central bank from being treated as authority on every topic.
    """
    supporting = [item for item in claim.evidence if item.supports_claim]
    authoritative_ids = set(authoritative_source_ids)
    primary = [item for item in supporting if item.source_id in authoritative_ids]
    publishers = tuple(sorted({item.publisher.casefold().strip() for item in supporting}))
    primary_urls = tuple(sorted({item.url for item in primary}))

    if primary:
        return ClaimVerification(
            claim.claim_id, VerificationStatus.VERIFIED, publishers, primary_urls,
            "Supported by a designated authoritative primary source.",
        )
    if len(publishers) >= minimum_independent_publishers:
        return ClaimVerification(
            claim.claim_id, VerificationStatus.VERIFIED, publishers, (),
            "Supported by multiple distinct publishers; check syndication before publication.",
        )
    if supporting:
        return ClaimVerification(
            claim.claim_id, VerificationStatus.NEEDS_REVIEW, publishers, (),
            "Only one independent publisher is represented; corroboration is required.",
        )
    return ClaimVerification(
        claim.claim_id, VerificationStatus.UNVERIFIED, (), (),
        "No evidence marked as supporting this claim.",
    )
