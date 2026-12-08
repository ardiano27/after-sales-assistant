"""Module A agent construction with LangChain ``create_agent``.

The agent is a real tool-calling agent.  The Streamlit chat sends CSV/ticket
questions here; the agent decides which tool to call, and this module captures
the tool name, arguments and output so the UI can show genuine execution
evidence.

Document questions are intentionally routed to the RAG pipeline directly (see
``chat_service``) so page citations cannot be paraphrased away.  The agent still
has the knowledge-base tool available for mixed questions.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from langchain.agents import create_agent
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

from src.config import get_settings
from src.llm import get_chat_model
from src.tools import AGENT_TOOLS

SYSTEM_PROMPT = """You are the After-Sales Support Assistant for the SmartHub X2 home
gateway. You help first-line support agents and customers.

Tool rules:
1. For a ticket ID or serial number, call search_service_ticket. Never invent a
   ticket, a status or a resolution.
2. For ticket counts or status statistics, call count_tickets_by_status. Report
   Open, In progress and Closed separately, and also the combined active count.
3. For product, warranty, troubleshooting or policy questions, call
   search_knowledge_base. If you use it, reproduce its answer and its Sources
   section exactly; do not invent filenames or page numbers.
4. If the knowledge-base tool refuses because evidence is insufficient, repeat
   the refusal. Do not answer from general knowledge.
5. Safety first: if the customer reports smoke, a burning smell, liquid inside
   the unit, sparks or fire, do not troubleshoot. Tell them to switch the unit
   off, unplug it and not open the case, and say that a P1 ticket must be opened
   immediately.
6. Do not perform actions that need a human (refund approval, account changes,
   complaints). Explain the handoff instead.
7. Be concise, friendly and factual. Answer in the user's language.
"""


class AgentError(RuntimeError):
    """Raised when the agent cannot complete a request."""


@dataclass
class ToolExecution:
    """One captured tool call and its result."""

    tool: str
    args: dict[str, object] = field(default_factory=dict)
    output: str | None = None
    call_id: str = ""


@dataclass
class AgentResult:
    """Final agent answer plus the tool executions that produced it."""

    answer: str
    tool_trace: list[ToolExecution] = field(default_factory=list)
    message_count: int = 0


def _message_text(message) -> str:
    """Extract plain text from a LangChain message with block content."""
    content = getattr(message, "content", "")
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for block in content:
            if isinstance(block, str):
                parts.append(block)
            elif isinstance(block, dict):
                text = block.get("text")
                if text:
                    parts.append(str(text))
        return "\n".join(part for part in parts if part).strip()
    return str(content).strip()


def _history_messages(history: list[dict[str, str]] | None):
    """Convert simple role/content dictionaries to LangChain messages."""
    if not history:
        return []
    messages = []
    for item in history[-6:]:
        role = str(item.get("role", "")).lower()
        content = str(item.get("content", "")).strip()
        if not content:
            continue
        if role == "user":
            messages.append(HumanMessage(content=content))
        elif role in {"assistant", "ai"}:
            messages.append(AIMessage(content=content))
    return messages


def _capture_trace(messages) -> list[ToolExecution]:
    """Pair assistant tool calls with their tool results."""
    trace: list[ToolExecution] = []
    pending: dict[str, ToolExecution] = {}
    for message in messages:
        if isinstance(message, AIMessage):
            for call in getattr(message, "tool_calls", []) or []:
                execution = ToolExecution(
                    tool=str(call.get("name", "unknown")),
                    args=dict(call.get("args", {}) or {}),
                    call_id=str(call.get("id", "")),
                )
                trace.append(execution)
                if execution.call_id:
                    pending[execution.call_id] = execution
        elif isinstance(message, ToolMessage):
            call_id = str(getattr(message, "tool_call_id", ""))
            output = _message_text(message)
            execution = pending.get(call_id)
            if execution is None:
                execution = ToolExecution(
                    tool=str(getattr(message, "name", "unknown")),
                    call_id=call_id,
                )
                trace.append(execution)
            execution.output = output
    return trace


_default_agent = None


def build_agent(model=None):
    """Build the tool-calling agent with ``create_agent``.

    ``model`` is injectable so tests can run the real agent graph with a
    scripted fake model and no network access.  The default agent is cached in a
    module-level variable instead of ``lru_cache`` because some chat models are
    not hashable.
    """
    global _default_agent
    if model is not None:
        return create_agent(
            model=model,
            tools=AGENT_TOOLS,
            system_prompt=SYSTEM_PROMPT,
            name="after_sales_support_agent",
        )
    if _default_agent is None:
        _default_agent = create_agent(
            model=get_chat_model(),
            tools=AGENT_TOOLS,
            system_prompt=SYSTEM_PROMPT,
            name="after_sales_support_agent",
        )
    return _default_agent


def ask_agent(
    question: str,
    history: list[dict[str, str]] | None = None,
    agent=None,
) -> AgentResult:
    """Run the agent on one question and capture its tool executions."""
    if not isinstance(question, str) or not question.strip():
        raise ValueError("Please type a question first.")
    question = question.strip()
    settings = get_settings()
    if len(question) > settings.max_question_chars:
        raise ValueError(
            f"The question is too long. Keep it under "
            f"{settings.max_question_chars} characters."
        )

    active_agent = agent or build_agent()
    messages = [*_history_messages(history), HumanMessage(content=question)]
    try:
        result = active_agent.invoke(
            {"messages": messages},
            config={"recursion_limit": 8},
        )
    except Exception as exc:
        raise AgentError(f"The agent could not complete the request: {exc}") from exc

    output_messages = result.get("messages", []) if isinstance(result, dict) else []
    trace = _capture_trace(output_messages)

    answer = ""
    for message in reversed(output_messages):
        if isinstance(message, AIMessage):
            text = _message_text(message)
            if text:
                answer = text
                break

    if not answer:
        if trace and trace[-1].output:
            answer = (
                "I completed the tool call but did not receive a final summary. "
                "Tool output:\n\n" + trace[-1].output
            )
        else:
            answer = (
                "I could not produce an answer for that request. Please rephrase "
                "it or contact a human support agent."
            )

    return AgentResult(
        answer=answer.strip(),
        tool_trace=trace,
        message_count=len(output_messages),
    )


def clear_agent_cache() -> None:
    """Clear the cached agent (used after changing the model configuration)."""
    global _default_agent
    _default_agent = None
