"""Tests for deterministic intent routing."""

from __future__ import annotations

import pytest

from src.router import (
    Route,
    classify,
    extract_identifier,
    extract_status_filter,
)


def test_document_question() -> None:
    assert classify("What is the warranty period of the gateway?") == Route.KNOWLEDGE_BASE
    assert classify("What does three short red blinks mean?") == Route.KNOWLEDGE_BASE


def test_ticket_lookup() -> None:
    assert classify("What is the status of T-2025-1026?") == Route.TICKET_LOOKUP
    assert classify("Show me ticket SHX2-24-008731") == Route.TICKET_LOOKUP


def test_ticket_stats() -> None:
    assert (
        classify("How many tickets are open and how many are in progress?")
        == Route.TICKET_STATS
    )
    assert classify("Give me the ticket statistics") == Route.TICKET_STATS


def test_safety_priority() -> None:
    question = "My ticket T-2025-1026 smells like burning plastic; can I get a refund?"
    assert classify(question) == Route.SAFETY_ESCALATION
    assert classify("There is smoke coming from the unit") == Route.SAFETY_ESCALATION
    assert classify("liquid spilled inside the gateway") == Route.SAFETY_ESCALATION


def test_human_handoff() -> None:
    assert classify("I want a refund for my gateway") == Route.HUMAN_HANDOFF
    assert classify("Please file a complaint about the service") == Route.HUMAN_HANDOFF
    assert classify("I need to speak to a human agent") == Route.HUMAN_HANDOFF
    assert classify("Tolong batalkan tiket saya") == Route.HUMAN_HANDOFF


def test_empty_question() -> None:
    with pytest.raises(ValueError):
        classify("   ")


def test_extract_identifier() -> None:
    assert extract_identifier("status of t-2025-1026 please") == "T-2025-1026"
    assert extract_identifier("serial shx2-24-008731") == "SHX2-24-008731"
    assert extract_identifier("no identifier here") is None


def test_extract_status_filter() -> None:
    assert extract_status_filter("how many open tickets?") == "Open"
    assert extract_status_filter("how many are in progress?") == "In progress"
    assert extract_status_filter("how many closed tickets?") == "Closed"
    # A combined question must not silently pick one status.
    assert (
        extract_status_filter("how many are open and how many are in progress?")
        == "all"
    )
