"""Tests for the ``create_agent`` construction and trace capture."""

from __future__ import annotations

import pytest
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langchain_core.outputs import ChatGeneration, ChatResult

from src.agent import (
    AgentError,
    ToolExecution,
    _capture_trace,
    ask_agent,
    build_agent,
    clear_agent_cache,
)


def test_agent_is_built_with_create_agent(monkeypatch) -> None:
    captured: dict[str, object] = {}

    def fake_create_agent(**kwargs):
        captured.update(kwargs)
        return object()

    monkeypatch.setattr("src.agent.create_agent", fake_create_agent)
    clear_agent_cache()
    model = object()
    build_agent(model=model)
    clear_agent_cache()

    assert captured["model"] is model
    tool_names = {tool.name for tool in captured["tools"]}
    assert tool_names == {
        "search_service_ticket",
        "count_tickets_by_status",
        "search_knowledge_base",
    }
    assert "SmartHub X2" in captured["system_prompt"]
    assert captured["name"] == "after_sales_support_agent"


def test_capture_trace_pairs_tool_calls() -> None:
    messages = [
        HumanMessage(content="How many tickets are open?"),
        AIMessage(
            content="",
            tool_calls=[
                {
                    "name": "count_tickets_by_status",
                    "args": {"status": "Open"},
                    "id": "call_1",
                    "type": "tool_call",
                }
            ],
        ),
        ToolMessage(
            content="Open: 5",
            tool_call_id="call_1",
            name="count_tickets_by_status",
        ),
        AIMessage(content="There are 5 open tickets."),
    ]
    trace = _capture_trace(messages)
    assert trace == [
        ToolExecution(
            tool="count_tickets_by_status",
            args={"status": "Open"},
            output="Open: 5",
            call_id="call_1",
        )
    ]


class _FakeAgent:
    def __init__(self) -> None:
        self.messages = [
            HumanMessage(content="How many tickets are open?"),
            AIMessage(
                content="",
                tool_calls=[
                    {
                        "name": "count_tickets_by_status",
                        "args": {"status": "Open"},
                        "id": "call_9",
                        "type": "tool_call",
                    }
                ],
            ),
            ToolMessage(
                content="Open: 5\nIn progress: 3",
                tool_call_id="call_9",
                name="count_tickets_by_status",
            ),
            AIMessage(content="There are 5 open and 3 in-progress tickets."),
        ]

    def invoke(self, payload, config=None):
        return {"messages": self.messages}


def test_ask_agent_returns_answer_and_trace() -> None:
    result = ask_agent("How many tickets are open?", agent=_FakeAgent())
    assert "5 open" in result.answer
    assert len(result.tool_trace) == 1
    assert result.tool_trace[0].tool == "count_tickets_by_status"
    assert result.tool_trace[0].args == {"status": "Open"}
    assert "In progress: 3" in (result.tool_trace[0].output or "")


def test_ask_agent_validates_question() -> None:
    with pytest.raises(ValueError):
        ask_agent("   ", agent=_FakeAgent())


class _ScriptedChatModel(BaseChatModel):
    """A real LangChain chat model that returns scripted messages.

    It is used to exercise the actual ``create_agent`` graph without a network
    call: the first message requests a tool, the second is the final answer.
    """

    responses: list[AIMessage]
    position: int = 0

    @property
    def _llm_type(self) -> str:
        return "scripted-test-model"

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        position = min(self.position, len(self.responses) - 1)
        self.position += 1
        return ChatResult(
            generations=[ChatGeneration(message=self.responses[position])]
        )

    def bind_tools(self, tools, **kwargs):
        return self


def test_real_agent_graph_calls_a_real_tool() -> None:
    model = _ScriptedChatModel(
        responses=[
            AIMessage(
                content="",
                tool_calls=[
                    {
                        "name": "count_tickets_by_status",
                        "args": {"status": "open"},
                        "id": "call_real",
                        "type": "tool_call",
                    }
                ],
            ),
            AIMessage(
                content="There are 5 open tickets and 3 in progress.",
            ),
        ]
    )
    clear_agent_cache()
    agent = build_agent(model=model)
    try:
        result = ask_agent("How many tickets are open?", agent=agent)
    finally:
        clear_agent_cache()

    assert "5 open tickets" in result.answer
    assert len(result.tool_trace) == 1
    assert result.tool_trace[0].tool == "count_tickets_by_status"
    assert "Total tickets: 35" in (result.tool_trace[0].output or "")
    assert "Open: 5" in (result.tool_trace[0].output or "")
