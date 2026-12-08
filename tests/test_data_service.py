"""Tests for the read-only CSV data layer."""

from __future__ import annotations

import pytest

from src.data_service import (
    DataError,
    InputValidationError,
    canonical_status,
    count_tickets,
    dataset_summary,
    filter_tickets,
    find_tickets,
    has_error_code,
    load_tickets,
    missing_error_code_ids,
    normalise_error_code,
    status_counts,
    ticket_flags,
)


def test_load_35_tickets() -> None:
    tickets = load_tickets()
    assert len(tickets) == 35
    assert len({ticket.ticket_id for ticket in tickets}) == 35
    assert all(ticket.ticket_id.startswith("T-2025-") for ticket in tickets)


def test_status_counts_match_readme() -> None:
    counts = status_counts()
    assert counts["Open"] == 5
    assert counts["In progress"] == 3
    assert counts["Closed"] == 27
    assert counts["Active"] == 8
    assert counts["Total"] == 35


def test_count_and_filter_tickets() -> None:
    assert count_tickets("all") == 35
    assert count_tickets("open") == 5
    assert count_tickets("in_progress") == 3
    assert count_tickets("closed") == 27
    assert len(filter_tickets("Open")) == 5
    assert {ticket.status for ticket in filter_tickets("In progress")} == {
        "In progress"
    }


def test_missing_error_codes() -> None:
    ids = missing_error_code_ids()
    assert len(ids) == 8
    assert "T-2025-1026" in ids
    assert "T-2025-1031" in ids
    tickets = {ticket.ticket_id: ticket for ticket in load_tickets()}
    for ticket_id in ids:
        assert not has_error_code(tickets[ticket_id])


def test_empty_code_is_not_a_fault() -> None:
    assert normalise_error_code("") is None
    assert normalise_error_code("N/A") is None
    assert normalise_error_code(" n/a ") is None
    assert normalise_error_code("E-07") == "E-07"

    ticket = next(t for t in load_tickets() if t.ticket_id == "T-2025-1026")
    flags = ticket_flags(ticket)
    assert any(flag.startswith("NO ERROR CODE RECORDED") for flag in flags)
    # The row explicitly says the missing value is not a fault by itself.
    missing_flag = next(
        flag for flag in flags if flag.startswith("NO ERROR CODE RECORDED")
    )
    assert "not a fault code" in missing_flag.lower()
    assert "must not be treated as an error" in missing_flag.lower()


def test_burning_smell_ticket_is_escalated() -> None:
    ticket = next(t for t in load_tickets() if t.ticket_id == "T-2025-1026")
    assert ticket.status == "Open"
    assert "burning smell" in ticket.symptom.lower()
    flags = ticket_flags(ticket)
    assert any(flag.startswith("SAFETY ESCALATION") for flag in flags)
    assert "T-2025-1026" in dataset_summary()["safety_ids"]


def test_refund_case() -> None:
    ticket = next(t for t in load_tickets() if t.ticket_id == "T-2025-1012")
    flags = ticket_flags(ticket)
    assert any(flag.startswith("REFUND RULE") for flag in flags)


def test_goodwill_case() -> None:
    ticket = next(t for t in load_tickets() if t.ticket_id == "T-2025-1031")
    flags = ticket_flags(ticket)
    assert any(flag.startswith("GOODWILL RULE") for flag in flags)


def test_find_by_ticket_and_serial() -> None:
    by_id = find_tickets("T-2025-1001")
    assert len(by_id) == 1
    assert by_id[0].serial_number == "SHX2-24-008731"

    by_serial = find_tickets("shx2-24-008731")
    assert len(by_serial) == 1
    assert by_serial[0].ticket_id == "T-2025-1001"

    assert find_tickets("T-9999-9999") == []
    assert find_tickets("SHX2") == []


def test_invalid_inputs() -> None:
    with pytest.raises(InputValidationError):
        canonical_status("archived")
    with pytest.raises(InputValidationError):
        find_tickets("")
    with pytest.raises(InputValidationError):
        find_tickets("x" * 65)
    with pytest.raises(DataError):
        load_tickets("does-not-exist.csv")
