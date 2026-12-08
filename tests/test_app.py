"""Streamlit UI tests using the official ``AppTest`` harness."""

from __future__ import annotations

from pathlib import Path

from streamlit.testing.v1 import AppTest

APP_PATH = Path(__file__).resolve().parents[1] / "app.py"


def _app() -> AppTest:
    app = AppTest.from_file(str(APP_PATH), default_timeout=240)
    app.run()
    return app


def test_app_starts_without_exception() -> None:
    app = _app()
    assert not app.exception
    assert any("After-Sales Support Assistant" in title.value for title in app.title)
    labels = " ".join(tab.label for tab in app.tabs)
    assert "Chat" in labels
    assert "Knowledge base" in labels
    assert "Tickets" in labels
    assert "About" in labels


def test_ticket_metrics_match_dataset() -> None:
    app = _app()
    metrics = {metric.label: metric.value for metric in app.metric}
    assert metrics["Total"] == "35"
    assert metrics["Open"] == "5"
    assert metrics["In progress"] == "3"
    assert metrics["Closed"] == "27"
    assert metrics["Active"] == "8"


def test_chat_executes_real_ticket_tool() -> None:
    app = _app()
    app.chat_input(key="chat_input").set_value(
        "How many tickets are open and how many are in progress?"
    ).run()
    assert not app.exception
    messages = app.session_state["messages"]
    assert len(messages) == 2
    assistant = messages[1]
    assert assistant["route"] == "ticket_stats"
    assert "Total tickets: 35" in assistant["content"]
    assert "Open: 5" in assistant["content"]
    assert "In progress: 3" in assistant["content"]
    assert assistant["trace"][0]["tool"] == "count_tickets_by_status"


def test_chat_safety_escalation_is_visible() -> None:
    app = _app()
    app.chat_input(key="chat_input").set_value(
        "There is a burning smell coming from the gateway"
    ).run()
    assert not app.exception
    assistant = app.session_state["messages"][1]
    assert assistant["route"] == "safety_escalation"
    assert "unplug" in assistant["content"].lower()
    assert any("Safety route" in item.value for item in app.warning)


def test_ticket_lookup_shows_safety_flag() -> None:
    app = _app()
    app.text_input(key="ticket_identifier").set_value("T-2025-1026")
    app.button(key="ticket_lookup").click().run()
    assert not app.exception
    assert any("SAFETY ESCALATION" in item.value for item in app.error)
    assert any("T-2025-1026" in item.value for item in app.code)


def test_knowledge_base_answer_has_citation() -> None:
    app = _app()
    app.text_input(key="kb_question").set_value(
        "What is the warranty period of the gateway?"
    )
    app.button(key="kb_submit").click().run()
    assert not app.exception
    markdown = " ".join(item.value for item in app.markdown)
    assert "24 months" in markdown
    assert "Warranty_and_Service_Policy__WAR-POL-211.pdf" in markdown
    assert "page 1" in markdown


def test_chat_refusal_is_labelled_as_refusal() -> None:
    app = _app()
    app.chat_input(key="chat_input").set_value(
        "What is the default Wi-Fi password?"
    ).run()
    assert not app.exception
    assistant = app.session_state["messages"][1]
    assert assistant["refused"] is True
    assert "cannot answer" in assistant["content"].lower()
    assert any("refused" in item.value.lower() for item in app.error)

