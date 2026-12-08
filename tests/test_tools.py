"""Tests for the three custom LangChain tools."""

from __future__ import annotations

from src.data_service import load_tickets
from src.tools import (
    AGENT_TOOLS,
    count_tickets_by_status,
    search_knowledge_base,
    search_service_ticket,
)


def test_tools_are_registered_and_described() -> None:
    names = {tool.name for tool in AGENT_TOOLS}
    assert names == {
        "search_service_ticket",
        "count_tickets_by_status",
        "search_knowledge_base",
    }
    assert len(AGENT_TOOLS) >= 2
    for tool in AGENT_TOOLS:
        assert tool.description.strip()
        assert tool.args


def test_search_by_ticket_id() -> None:
    output = search_service_ticket.invoke({"identifier": "T-2025-1001"})
    assert "Ticket: T-2025-1001" in output
    assert "SHX2-24-008731" in output
    assert "service_tickets.csv" in output


def test_search_by_serial() -> None:
    output = search_service_ticket.invoke({"identifier": "SHX2-24-008731"})
    assert "T-2025-1001" in output


def test_search_safety_ticket_shows_escalation() -> None:
    output = search_service_ticket.invoke({"identifier": "T-2025-1026"})
    assert "SAFETY ESCALATION" in output
    assert "burning" in output.lower()


def test_search_missing_ticket_does_not_invent() -> None:
    output = search_service_ticket.invoke({"identifier": "T-9999-9999"})
    assert "NOT FOUND" in output
    assert "No record was invented" in output


def test_search_invalid_inputs_return_friendly_errors() -> None:
    empty = search_service_ticket.invoke({"identifier": "   "})
    assert empty.startswith("ERROR:")
    assert "ticket ID" in empty

    too_long = search_service_ticket.invoke({"identifier": "x" * 65})
    assert too_long.startswith("ERROR:")
    assert "too long" in too_long


def test_count_all_and_per_status() -> None:
    all_output = count_tickets_by_status.invoke({"status": "all"})
    assert "Total tickets: 35" in all_output
    assert "Open: 5" in all_output
    assert "In progress: 3" in all_output
    assert "Closed: 27" in all_output
    assert "Active (Open + In progress): 8" in all_output

    open_output = count_tickets_by_status.invoke({"status": "open"})
    assert "Matching tickets: 5" in open_output

    progress_output = count_tickets_by_status.invoke({"status": "in_progress"})
    assert "Matching tickets: 3" in progress_output


def test_count_invalid_status() -> None:
    output = count_tickets_by_status.invoke({"status": "archived"})
    assert output.startswith("ERROR:")
    assert "Allowed values" in output


def test_tool_data_matches_csv() -> None:
    tickets = load_tickets()
    output = count_tickets_by_status.invoke({"status": "all"})
    assert f"Total tickets: {len(tickets)}" in output


def test_knowledge_base_tool_returns_citations() -> None:
    output = search_knowledge_base.invoke(
        {"question": "What is the warranty period of the gateway?"}
    )
    assert "Warranty_and_Service_Policy__WAR-POL-211.pdf" in output
    assert "page 1" in output
    assert "24 months" in output


def test_knowledge_base_tool_refuses_unknown() -> None:
    output = search_knowledge_base.invoke(
        {"question": "What is the default Wi-Fi password?"}
    )
    assert "cannot answer" in output.lower()
