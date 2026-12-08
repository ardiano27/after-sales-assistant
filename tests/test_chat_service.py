"""Tests for high-level routing and chat orchestration."""

from __future__ import annotations

import pytest

from src.agent import AgentError, AgentResult, ToolExecution
from src.chat_service import answer_chat
from src.llm import reset_llm_runtime
from src.rag import RagAnswer, Source
from src.router import Route


@pytest.fixture(autouse=True)
def _reset_llm() -> None:
    reset_llm_runtime()
    yield
    reset_llm_runtime()


def test_burning_smell_escalates(monkeypatch) -> None:
    monkeypatch.setattr("src.chat_service.llm_usable", lambda: False)
    result = answer_chat("My gateway smells like burning plastic, what should I do?")
    assert result.route == Route.SAFETY_ESCALATION
    assert result.mode == "policy"
    assert "unplug" in result.answer.lower()
    assert "P1" in result.answer
    assert any(
        source.filename == "Troubleshooting_Guide_and_FAQ__FAQ-TS-212.pdf"
        and source.page == 6
        for source in result.sources
    )


def test_safety_beats_ticket_and_refund(monkeypatch) -> None:
    monkeypatch.setattr("src.chat_service.llm_usable", lambda: False)
    result = answer_chat(
        "Ticket T-2025-1026 has a burning smell. I want a refund now."
    )
    assert result.route == Route.SAFETY_ESCALATION
    assert "Related ticket" in result.answer
    assert "T-2025-1026" in result.answer
    assert "SAFETY ESCALATION" in result.answer


def test_human_handoff(monkeypatch) -> None:
    monkeypatch.setattr("src.chat_service.llm_usable", lambda: False)
    result = answer_chat("I want a refund for my gateway.")
    assert result.route == Route.HUMAN_HANDOFF
    assert result.mode == "policy"
    assert "human" in result.answer.lower()
    assert "cannot approve refunds" in result.answer
    assert result.sources


def test_ticket_stats_direct_tool(monkeypatch) -> None:
    monkeypatch.setattr("src.chat_service.llm_usable", lambda: False)
    result = answer_chat("How many tickets are open and how many are in progress?")
    assert result.route == Route.TICKET_STATS
    assert result.mode == "direct-tool"
    assert "Total tickets: 35" in result.answer
    assert "Open: 5" in result.answer
    assert "In progress: 3" in result.answer
    assert result.tool_trace[0].tool == "count_tickets_by_status"
    assert result.tool_trace[0].args == {"status": "all"}


def test_ticket_lookup_direct_tool(monkeypatch) -> None:
    monkeypatch.setattr("src.chat_service.llm_usable", lambda: False)
    result = answer_chat("What is the status of T-2025-1026?")
    assert result.route == Route.TICKET_LOOKUP
    assert result.mode == "direct-tool"
    assert "Ticket: T-2025-1026" in result.answer
    assert "SAFETY ESCALATION" in result.answer
    assert result.tool_trace[0].args == {"identifier": "T-2025-1026"}


def test_ticket_lookup_not_found(monkeypatch) -> None:
    monkeypatch.setattr("src.chat_service.llm_usable", lambda: False)
    result = answer_chat("What is the status of T-9999-9999?")
    assert "NOT FOUND" in result.answer
    assert "No record was invented" in result.answer


def test_ticket_stats_use_agent_when_available(monkeypatch) -> None:
    monkeypatch.setattr("src.chat_service.llm_usable", lambda: True)
    monkeypatch.setattr(
        "src.chat_service.ask_agent",
        lambda question, history=None: AgentResult(
            answer="There are 5 open and 3 in-progress tickets.",
            tool_trace=[
                ToolExecution(
                    tool="count_tickets_by_status",
                    args={"status": "all"},
                    output="Open: 5\nIn progress: 3",
                )
            ],
        ),
    )
    result = answer_chat("How many tickets are open?")
    assert result.mode == "agent"
    assert result.tool_trace[0].tool == "count_tickets_by_status"


def test_agent_failure_falls_back_to_direct_tool(monkeypatch) -> None:
    monkeypatch.setattr("src.chat_service.llm_usable", lambda: True)
    monkeypatch.setattr(
        "src.chat_service.ask_agent",
        lambda question, history=None: (_ for _ in ()).throw(
            AgentError("401 - API key expired")
        ),
    )
    result = answer_chat("What is the status of T-2025-1001?")
    assert result.mode == "direct-tool"
    assert "T-2025-1001" in result.answer
    assert "401" in result.notice


def test_document_question_uses_rag(monkeypatch) -> None:
    source = Source(
        filename="Warranty_and_Service_Policy__WAR-POL-211.pdf",
        page=1,
        doc_code="WAR-POL-211",
        relevance=0.9,
        excerpt="SmartHub gateway 24 months",
    )
    monkeypatch.setattr(
        "src.chat_service.answer_question",
        lambda question: RagAnswer(
            answer="The gateway has a 24-month warranty.",
            sources=[source],
            refused=False,
            sufficient=True,
            mode="llm",
        ),
    )
    result = answer_chat("What is the warranty period of the gateway?")
    assert result.route == Route.KNOWLEDGE_BASE
    assert result.mode == "llm"
    assert result.sources[0].page == 1
    assert "Grounded LLM answer" in result.notice


def test_rag_error_is_reported(monkeypatch) -> None:
    from src.rag import RagError

    def boom(question):
        raise RagError("index unavailable")

    monkeypatch.setattr("src.chat_service.answer_question", boom)
    result = answer_chat("What is the warranty period?")
    assert result.mode == "error"
    assert "index unavailable" in result.answer


def test_unknown_document_question_can_refuse(monkeypatch) -> None:
    monkeypatch.setattr("src.chat_service.llm_usable", lambda: False)
    result = answer_chat("What is the default Wi-Fi password?")
    assert result.route == Route.KNOWLEDGE_BASE
    assert result.refused is True
    assert "cannot answer" in result.answer.lower()
