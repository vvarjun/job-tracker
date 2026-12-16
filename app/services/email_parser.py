"""Pure functions that read an email and decide what it means.

No network or database here, so these are easy to unit test.
"""
import re
from typing import Iterable, Optional, TypeVar

from ..models import Status

# Checked in this order. Rejections come first because they often mention
# "interview" too ("Thank you for interviewing with us... unfortunately").
_RULES = [
    (Status.REJECTED, [
        r"unfortunately", r"not (be )?moving forward", r"decided to (move|proceed) forward with other",
        r"other candidates", r"not been selected", r"regret to inform", r"position has been filled",
        r"will not be proceeding", r"not a fit at this time",
    ]),
    (Status.OFFER, [
        r"offer letter", r"pleased to offer", r"happy to offer", r"extend (you )?an offer",
        r"job offer",
    ]),
    (Status.INTERVIEW, [
        r"schedule (an |a |your )?(interview|call|chat)", r"interview (invitation|invite|request)",
        r"invite you (to|for) (an |a )?interview", r"next round", r"technical round",
        r"calendly\.com", r"book a time", r"availability for (an |a )?(interview|call)",
    ]),
    (Status.ASSESSMENT, [
        r"assessment", r"coding (test|challenge)", r"take[- ]home", r"hackerrank", r"codility",
        r"online test",
    ]),
    (Status.APPLIED, [
        r"application (has been )?received", r"thank(s| you) for (applying|your application)",
        r"we('ve| have) received your application",
    ]),
]

_COMPILED = [(status, re.compile("|".join(patterns), re.IGNORECASE)) for status, patterns in _RULES]


def classify(subject: str, body: str) -> Optional[Status]:
    """Return the status an email suggests, or None if it isn't about an application."""
    text = f"{subject or ''}\n{body or ''}"
    for status, pattern in _COMPILED:
        if pattern.search(text):
            return status
    return None


# Order of progress. Rejected/withdrawn are final and handled separately.
_RANK = {Status.APPLIED: 0, Status.ASSESSMENT: 1, Status.INTERVIEW: 2, Status.OFFER: 3}
_FINAL = {Status.REJECTED, Status.WITHDRAWN}


def should_update(current: Status, detected: Optional[Status]) -> bool:
    """Only move an application forward; never undo a final outcome.

    Example: an old "thanks for applying" email synced after an interview
    invite must not move the status back to "applied".
    """
    if detected is None or current in _FINAL or detected == current:
        return False
    if detected == Status.REJECTED:
        return True
    return detected in _RANK and _RANK[detected] > _RANK.get(current, -1)


def _normalize(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", text.lower())


T = TypeVar("T")


def match_company(sender: str, subject: str, body: str, applications: Iterable[T]) -> Optional[T]:
    """Find the application whose company appears in the sender, subject or body.

    Each application needs a `.company` attribute. The longest matching name wins,
    so "Material Depot" beats "Depot" if both are tracked.
    """
    sender_n = _normalize(sender or "")
    text_n = _normalize(f"{subject or ''} {(body or '')[:3000]}")
    best, best_len = None, 0
    for app in applications:
        name = _normalize(app.company)
        if len(name) < 3:  # too short to match reliably ("HP", "X")
            continue
        if (name in sender_n or name in text_n) and len(name) > best_len:
            best, best_len = app, len(name)
    return best
