"""Intent routing for the support assistant.

Priority order is deliberate:

1. **Safety** — smoke, burning smell, liquid, sparks or fire always escalate,
   even if the same message also mentions a ticket or a refund.
2. **Human handoff** — requests that need a person to perform an action.
3. **Ticket lookup** — an explicit ticket ID or serial number.
4. **Ticket statistics** — count/status questions about the CSV.
5. **Knowledge base** — everything else.

The router is deterministic and does not call an LLM.  It is a safety guard and
a cost/latency optimisation, not a replacement for the agent.
"""

from __future__ import annotations

import re
from enum import Enum

from src.config import (
    HUMAN_ACTION_PATTERNS,
    SAFETY_TERMS,
    SERIAL_PATTERN,
    TICKET_ID_PATTERN,
)


class Route(str, Enum):
    """The four required behaviour classes plus human handoff."""

    SAFETY_ESCALATION = "safety_escalation"
    HUMAN_HANDOFF = "human_handoff"
    TICKET_LOOKUP = "ticket_lookup"
    TICKET_STATS = "ticket_stats"
    KNOWLEDGE_BASE = "knowledge_base"


ROUTE_LABELS = {
    Route.SAFETY_ESCALATION: "Safety escalation (P1)",
    Route.HUMAN_HANDOFF: "Human handoff",
    Route.TICKET_LOOKUP: "Service-ticket lookup (CSV tool)",
    Route.TICKET_STATS: "Ticket statistics (CSV tool)",
    Route.KNOWLEDGE_BASE: "Knowledge base (RAG)",
}

_COUNT_WORDS = (
    r"how many|number of|count|total|statistics|stats|summary|berapa|jumlah"
)
_TICKET_WORDS = r"ticket|tickets|tiket|status|open|closed|in progress|active"


def _contains_term(text: str, term: str) -> bool:
    pattern = r"\b" + re.escape(term) + r"(?:s|es)?\b"
    return re.search(pattern, text, re.IGNORECASE) is not None


def is_safety_escalation(question: str) -> bool:
    """Return True for smoke/burning/liquid/fire language."""
    text = question.lower()
    return any(_contains_term(text, term) for term in SAFETY_TERMS)


def is_human_handoff(question: str) -> bool:
    """Return True when the user asks for an action only a human can perform."""
    return any(
        re.search(pattern, question, re.IGNORECASE)
        for pattern in HUMAN_ACTION_PATTERNS
    )


def has_ticket_identifier(question: str) -> bool:
    """Return True when the text contains a ticket ID or serial number."""
    return bool(
        re.search(TICKET_ID_PATTERN, question, re.IGNORECASE)
        or re.search(SERIAL_PATTERN, question.upper())
    )


def is_ticket_stats(question: str) -> bool:
    """Return True for count/statistics questions about tickets."""
    text = question.lower()
    if re.search(rf"\b({_COUNT_WORDS})\b", text) and re.search(
        rf"\b({_TICKET_WORDS})\b", text
    ):
        return True
    if re.search(r"\b(open|in progress|closed)\s+(tickets|tiket)\b", text):
        return True
    if re.search(r"\b(ticket|tiket)\s+(statistics|stats|summary|count)\b", text):
        return True
    if re.search(r"\b(list|show|which)\b.*\b(open|in progress|closed)\b.*\b(tickets|tiket)\b", text):
        return True
    return False


def is_ticket_lookup(question: str) -> bool:
    """Return True when the user is asking about a specific ticket record."""
    if has_ticket_identifier(question):
        return True
    text = question.lower()
    return bool(
        re.search(
            r"\b(ticket|serial|serial number|tiket)\b.*\b(status|lookup|look up|find|search|show|detail|details)\b",
            text,
        )
        or re.search(r"\b(status|details)\s+of\s+(the\s+)?(ticket|tiket)\b", text)
    )


def classify(question: str) -> Route:
    """Classify a user question into one of the supported routes."""
    if not isinstance(question, str) or not question.strip():
        raise ValueError("Please type a question first.")
    text = question.strip()

    if is_safety_escalation(text):
        return Route.SAFETY_ESCALATION
    if is_human_handoff(text):
        return Route.HUMAN_HANDOFF
    if is_ticket_lookup(text):
        return Route.TICKET_LOOKUP
    if is_ticket_stats(text):
        return Route.TICKET_STATS
    return Route.KNOWLEDGE_BASE


def route_label(route: Route) -> str:
    """Return a human-readable label for the UI."""
    return ROUTE_LABELS[route]


def extract_identifier(question: str) -> str | None:
    """Return the first ticket ID or serial number found in a question."""
    ticket = re.search(TICKET_ID_PATTERN, question, re.IGNORECASE)
    if ticket:
        return ticket.group(0).upper()
    serial = re.search(SERIAL_PATTERN, question.upper())
    if serial:
        return serial.group(0).upper()
    return None


def extract_status_filter(question: str) -> str:
    """Extract a status filter from a stats question.

    When the question asks about several statuses at once (for example "how
    many are open and how many are in progress"), the filter is ``all`` so the
    tool returns the complete breakdown instead of only one number.
    """
    text = question.lower()
    mentioned: set[str] = set()
    if "in progress" in text or "in-progress" in text or "in_progress" in text:
        mentioned.add("In progress")
    if re.search(r"\bclosed\b", text):
        mentioned.add("Closed")
    if re.search(r"\bopen\b", text):
        mentioned.add("Open")
    if len(mentioned) == 1:
        return next(iter(mentioned))
    return "all"
