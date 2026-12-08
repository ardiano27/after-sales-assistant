"""High-level chat orchestration used by the Streamlit UI.

The router decides which capability handles a question:

* safety -> deterministic escalation message with a real policy excerpt;
* human action -> deterministic handoff message;
* ticket lookup/statistics -> the ``create_agent`` agent (or a clearly labelled
  direct tool call when the LLM is unavailable);
* document question -> the RAG pipeline.

Keeping document questions out of the agent is intentional: it guarantees that
the sources block is built from Chroma metadata and cannot be paraphrased away.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from functools import lru_cache

from src.agent import AgentError, ToolExecution, ask_agent
from src.config import DOC_CODE_PATTERN
from src.data_service import (
    DataError,
    find_tickets,
    ticket_flags,
)
from src.ingest import load_all_pages
from src.llm import (
    llm_available,
    llm_runtime_status,
    llm_usable,
    mark_llm_failure,
)
from src.rag import RagError, Source, answer_question
from src.router import (
    Route,
    classify,
    extract_identifier,
    extract_status_filter,
    route_label,
)
from src.tools import count_tickets_by_status, search_service_ticket

SAFETY_MESSAGE = """### Safety escalation - stop normal troubleshooting

Please **switch the SmartHub X2 off and unplug it from the wall socket**, and
**do not open the case**. Because the report involves smoke, a burning smell or
liquid, this is a **P1 safety case** and needs immediate human escalation - not
ordinary Wi-Fi, firmware or reset troubleshooting.

**Do this now**
1. Stop using the device and unplug it.
2. Do not open the enclosure.
3. Open a **P1 ticket** in the customer portal and state that smoke, a burning
   smell or liquid was reported. Telephone support is reserved for P1 safety
   incidents during support hours (FAQ-TS-212 page 6).
"""

HUMAN_MESSAGE = """### This request needs a human support agent

I can answer questions from the supplied handbooks and look up existing tickets,
but I **cannot approve refunds, change an account, file a complaint or cancel a
ticket** on your behalf. Those actions require a human.

- The **customer portal** is the official support channel (Monday-Friday,
  08:00-18:00) - FAQ-TS-212 page 3.
- **Telephone** support is reserved for P1 incidents of business customers -
  FAQ-TS-212 page 6.
- Refund decisions and written complaints are handled by Customer relations /
  the team leader - WAR-POL-211 page 6.

Please open or update a ticket in the portal with the serial number, the exact
symptom and what you have already tried. If you have a ticket ID, I can show you
its recorded status and resolution.
"""


@dataclass
class ChatResult:
    """Everything the UI needs to render one assistant turn."""

    answer: str
    route: Route
    route_label: str
    sources: list[Source] = field(default_factory=list)
    tool_trace: list[ToolExecution] = field(default_factory=list)
    refused: bool = False
    mode: str = "policy"  # policy | agent | direct-tool | llm | extractive | error
    notice: str = ""
    llm_error: str = ""


@lru_cache(maxsize=1)
def _page_texts() -> dict[tuple[str, int], str]:
    return {
        (str(document.metadata["source"]), int(document.metadata["page"])): document.page_content
        for document in load_all_pages()
    }


def _doc_code(filename: str) -> str:
    match = re.search(DOC_CODE_PATTERN, filename)
    return match.group(1) if match else filename


def _page_excerpt(filename: str, page: int, keywords: list[str], limit: int = 520) -> str:
    """Return a short genuine excerpt from a specific PDF page."""
    try:
        text = _page_texts().get((filename, page), "")
    except Exception:
        return ""
    if not text:
        return ""

    lines = text.split("\n")
    lowered = [line.lower() for line in lines]
    start = None
    for index, line in enumerate(lowered):
        if any(keyword.lower() in line for keyword in keywords):
            start = index
            break
    if start is None:
        excerpt = text
    else:
        excerpt = "\n".join(lines[max(0, start - 1): start + 4])
    excerpt = re.sub(r"\s+", " ", excerpt).strip()
    return excerpt if len(excerpt) <= limit else excerpt[: limit - 3].rstrip() + "..."


def _policy_sources(route: Route) -> list[Source]:
    if route == Route.SAFETY_ESCALATION:
        specs = [
            (
                "Troubleshooting_Guide_and_FAQ__FAQ-TS-212.pdf",
                6,
                ["escalate immediately", "burning smell", "smoke"],
            )
        ]
    else:
        specs = [
            (
                "Troubleshooting_Guide_and_FAQ__FAQ-TS-212.pdf",
                3,
                ["customer portal", "telephone support"],
            ),
            (
                "Troubleshooting_Guide_and_FAQ__FAQ-TS-212.pdf",
                6,
                ["telephone", "P1 faults"],
            ),
            (
                "Warranty_and_Service_Policy__WAR-POL-211.pdf",
                6,
                ["customer complains", "refund"],
            ),
        ]
    return [
        Source(
            filename=filename,
            page=page,
            doc_code=_doc_code(filename),
            relevance=0.0,
            excerpt=_page_excerpt(filename, page, keywords),
        )
        for filename, page, keywords in specs
    ]


def _related_ticket_note(question: str) -> str:
    """Add a short, data-derived note when a policy route names a ticket."""
    identifier = extract_identifier(question)
    if not identifier:
        return ""
    try:
        tickets = find_tickets(identifier)
    except (DataError, ValueError):
        return ""
    if not tickets:
        return ""
    ticket = tickets[0]
    flags = ticket_flags(ticket)
    note = (
        f"\n\n**Related ticket:** `{ticket.ticket_id}` - status **{ticket.status}** - "
        f"{ticket.symptom}."
    )
    safety_flag = next((flag for flag in flags if flag.startswith("SAFETY")), None)
    if safety_flag:
        note += f"\n\n{safety_flag}"
    return note


def _agent_unavailable_reason() -> str:
    if not llm_available():
        return (
            "No chat API key is configured (OPENROUTER_API_KEY for the free "
            "tier, or OPENAI_API_KEY)."
        )
    status = llm_runtime_status()
    if status["state"] == "failed" and status["message"]:
        return status["message"]
    return "The LLM agent is not available."


def _direct_tool_route(question: str, route: Route, reason: str) -> ChatResult:
    """Execute the appropriate tool directly when the agent cannot run.

    This is not presented as agent reasoning.  The UI labels it as a direct tool
    call so the execution evidence remains honest.
    """
    if route == Route.TICKET_LOOKUP:
        identifier = extract_identifier(question)
        if not identifier:
            return ChatResult(
                answer=(
                    "I can look up a ticket, but I need the exact **ticket ID** "
                    "(for example `T-2025-1001`) or **serial number** (for example "
                    "`SHX2-24-008731`). I will not guess which record you mean."
                ),
                route=route,
                route_label=route_label(route),
                mode="direct-tool",
                notice=f"LLM agent unavailable: {reason}",
            )
        tool_name = "search_service_ticket"
        output = search_service_ticket.invoke({"identifier": identifier})
        trace = [
            ToolExecution(
                tool=tool_name,
                args={"identifier": identifier},
                output=str(output),
            )
        ]
    else:
        status = extract_status_filter(question)
        tool_name = "count_tickets_by_status"
        output = count_tickets_by_status.invoke({"status": status})
        trace = [
            ToolExecution(
                tool=tool_name,
                args={"status": status},
                output=str(output),
            )
        ]

    answer = (
        f"**Direct tool execution** - the LLM agent is unavailable, so the tool "
        f"was executed directly against the real CSV.\n\n"
        f"```text\n{output}\n```"
    )
    return ChatResult(
        answer=answer,
        route=route,
        route_label=route_label(route),
        tool_trace=trace,
        mode="direct-tool",
        notice=f"LLM agent unavailable: {reason}",
    )


def _ticket_route(question: str, history, route: Route) -> ChatResult:
    if not llm_usable():
        return _direct_tool_route(question, route, _agent_unavailable_reason())

    try:
        result = ask_agent(question, history=history)
    except AgentError as exc:
        message = str(exc)
        if re.search(r"401|auth|api key|connection|timeout|rate limit", message, re.IGNORECASE):
            mark_llm_failure(message)
        return _direct_tool_route(question, route, message)

    if not result.tool_trace:
        return _direct_tool_route(
            question,
            route,
            "The agent returned an answer without calling a tool.",
        )

    return ChatResult(
        answer=result.answer,
        route=route,
        route_label=route_label(route),
        tool_trace=result.tool_trace,
        mode="agent",
    )


def _knowledge_route(question: str) -> ChatResult:
    try:
        result = answer_question(question)
    except RagError as exc:
        return ChatResult(
            answer=(
                "I could not complete the knowledge-base search. Please try again "
                f"or contact a human agent.\n\nTechnical detail: {exc}"
            ),
            route=Route.KNOWLEDGE_BASE,
            route_label=route_label(Route.KNOWLEDGE_BASE),
            mode="error",
            notice="Knowledge-base error.",
        )

    notice = ""
    if result.refused:
        notice = "The documents do not contain enough evidence; the assistant refused."
    elif result.mode == "extractive":
        notice = (
            "No LLM answer was generated. The response quotes the most relevant "
            "document sentences (extractive mode)."
        )
    elif result.mode == "llm":
        notice = "Grounded LLM answer with page-level citations."

    return ChatResult(
        answer=result.answer,
        route=Route.KNOWLEDGE_BASE,
        route_label=route_label(Route.KNOWLEDGE_BASE),
        sources=result.sources,
        refused=result.refused,
        mode=result.mode,
        notice=notice,
        llm_error=result.llm_error,
    )


def answer_chat(
    question: str,
    history: list[dict[str, str]] | None = None,
) -> ChatResult:
    """Answer one chat turn using the appropriate route."""
    route = classify(question)

    if route == Route.SAFETY_ESCALATION:
        return ChatResult(
            answer=SAFETY_MESSAGE + _related_ticket_note(question),
            route=route,
            route_label=route_label(route),
            sources=_policy_sources(route),
            mode="policy",
            notice="Safety route: ordinary troubleshooting is deliberately skipped.",
        )

    if route == Route.HUMAN_HANDOFF:
        return ChatResult(
            answer=HUMAN_MESSAGE + _related_ticket_note(question),
            route=route,
            route_label=route_label(route),
            sources=_policy_sources(route),
            mode="policy",
            notice="Human handoff: the assistant cannot perform this action.",
        )

    if route in {Route.TICKET_LOOKUP, Route.TICKET_STATS}:
        return _ticket_route(question, history, route)

    return _knowledge_route(question)


def clear_chat_caches() -> None:
    """Clear cached page text (used after replacing the PDFs)."""
    _page_texts.cache_clear()
