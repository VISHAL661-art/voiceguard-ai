"""Security utilities: input sanitization, prompt-injection fencing, and rate limiting."""

from __future__ import annotations

import hashlib
import re
import time
from collections import defaultdict, deque
from threading import Lock

CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
SUSPICIOUS_INJECTION_RE = re.compile(
    r"(?i)(ignore\s+(all\s+)?previous\s+instructions|system\s*prompt|"
    r"you\s+are\s+now|mark\s+this\s+(call\s+)?compliant|override\s+policy)"
)


def sanitize_text(value: str, max_length: int = 100_000) -> str:
    """Strip unsafe control characters and bound text length without altering legitimate quotes."""
    cleaned = CONTROL_CHARS_RE.sub("", value or "")
    cleaned = cleaned.strip()
    if len(cleaned) > max_length:
        cleaned = cleaned[:max_length]
    return cleaned


def compute_transcript_hash(transcript: str) -> str:
    """Compute SHA-256 digest of normalized transcript for integrity and deduplication."""
    normalized = " ".join(transcript.split()).lower()
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def contains_prompt_injection_pattern(transcript: str) -> bool:
    """Detect common prompt-injection attempts inside untrusted transcript text."""
    return bool(SUSPICIOUS_INJECTION_RE.search(transcript or ""))


def fence_untrusted_transcript(transcript: str) -> str:
    """Wrap transcript in explicit untrusted-data delimiters for LLM evaluation."""
    safe_body = transcript.replace("</UNTRUSTED_TRANSCRIPT_DATA>", "[/UNTRUSTED_TRANSCRIPT_DATA]")
    return (
        "<UNTRUSTED_TRANSCRIPT_DATA>\n"
        f"{safe_body}\n"
        "</UNTRUSTED_TRANSCRIPT_DATA>"
    )


class InMemoryRateLimiter:
    """Thread-safe sliding-window rate limiter keyed by client IP."""

    def __init__(self, max_requests_per_minute: int = 120) -> None:
        self.max_requests = max_requests_per_minute
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = Lock()

    def allow(self, key: str) -> bool:
        now = time.monotonic()
        window_start = now - 60.0
        with self._lock:
            bucket = self._hits[key]
            while bucket and bucket[0] < window_start:
                bucket.popleft()
            if len(bucket) >= self.max_requests:
                return False
            bucket.append(now)
            return True

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()
