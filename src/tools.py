"""Custom LangChain tools for the After-Sales Support Assistant.

Module A requirements implemented here:
* more than two tools, all created with ``@tool``;
* real data access (CSV for tickets, Chroma for documents);
* explicit input validation with friendly error messages;
* no invented ticket records or document answers.

The functions return plain text because the agent and the Streamlit trace panel
both display text directly.
"""

from __future__ import annotations

from langchain_core.tools import tool

from src.data_service import (
    DataError,
    InputValidationError,
    canonical_status,
    count_tickets,
    filter_tickets,
    find_tickets,
    format_ticket,
    status_counts,
)

MAX_IDENTIFIER_LENGTH = 64


def _ticket_source_line() -> str:
    return "Source: service_tickets.csv (read-only teacher dataset)"


@tool
def search_service_ticket(identifier: str) -> str:
    """Find a service ticket by exact ticket ID or serial number.

    Use this tool whenever the user mentions a ticket ID (for example
    T-2025-1001) or a serial number (for example SHX2-24-008731).  It reads the
    real service_tickets.csv file and returns the ticket fields, plus safety,
    refund and goodwill notices.  It never invents a ticket.

    Args:
        identifier: A ticket ID or serial number exactly as the customer gave
            it.  Partial numbers are not accepted.
    """
    if not isinstance(identifier, str):
        return (
            "ERROR: The ticket identifier must be text. Provide a ticket ID "
            "such as T-2025-1001 or a serial number such as SHX2-24-008731."
        )
    cleaned = identifier.strip()
    if not cleaned:
        return (
            "ERROR: Please provide a ticket ID (for example T-2025-1001) or a "
            "serial number (for example SHX2-24-008731)."
        )
    if len(cleaned) > MAX_IDENTIFIER_LENGTH:
        return (
            "ERROR: That identifier is too long. Ticket IDs look like "
            "T-2025-1001 and serial numbers look like SHX2-24-008731."
        )

    try:
        tickets = find_tickets(cleaned)
    except InputValidationError as exc:
        return f"ERROR: {exc}"
    except DataError as exc:
        return f"ERROR: The ticket dataset could not be read: {exc}"

    if not tickets:
        return (
            f"NOT FOUND: No ticket matches {cleaned!r}. No record was invented. "
            "Ticket IDs look like T-2025-1001; serial numbers look like "
            "SHX2-24-008731. Please check the identifier and try again."
        )

    blocks = [format_ticket(ticket) for ticket in tickets]
    header = f"Found {len(tickets)} matching ticket(s).\n{_ticket_source_line()}"
    return header + "\n\n" + "\n\n---\n\n".join(blocks)


@tool
def count_tickets_by_status(status: str = "all") -> str:
    """Count service tickets by status in the real CSV dataset.

    Use this tool for questions such as "how many tickets are open", "how many
    are in progress", "how many tickets are closed", or "what are the ticket
    statistics".  Valid status values are Open, In progress, Closed and all.
    "Open tickets" in everyday language usually means both Open and In progress;
    the result reports both separately and also gives the combined active count.

    Args:
        status: One of "Open", "In progress", "Closed" or "all".  Defaults to
            "all" when the user asks for overall statistics.
    """
    try:
        canonical = canonical_status(status)
    except InputValidationError as exc:
        return f"ERROR: {exc}"

    try:
        tickets = filter_tickets("all")
        counts = status_counts(tickets)
        selected_count = count_tickets(canonical, tickets)
    except DataError as exc:
        return f"ERROR: The ticket dataset could not be read: {exc}"

    lines = [
        f"Ticket statistics for status filter: {canonical}",
        _ticket_source_line(),
        f"Total tickets: {counts['Total']}",
        f"Open: {counts['Open']}",
        f"In progress: {counts['In progress']}",
        f"Closed: {counts['Closed']}",
        f"Active (Open + In progress): {counts['Active']}",
    ]
    if canonical != "all":
        lines.insert(3, f"Matching tickets: {selected_count}")

    matching = filter_tickets(canonical, tickets)
    if matching:
        ids = [ticket.ticket_id for ticket in matching]
        shown = ids if len(ids) <= 12 else ids[:12]
        suffix = "" if len(ids) <= 12 else f" ... and {len(ids) - 12} more"
        lines.append("Ticket IDs: " + ", ".join(shown) + suffix)
    return "\n".join(lines)


@tool
def search_knowledge_base(question: str) -> str:
    """Answer a product, warranty, troubleshooting or policy question from the PDFs.

    Use this tool for questions that are not about a specific ticket record, for
    example "What is the warranty period of the gateway?" or "What does three
    short red blinks mean?".  It searches the Chroma knowledge base and returns
    an answer with the source filename and page number.  If the documents do not
    contain enough evidence, it refuses instead of inventing an answer.

    Args:
        question: The user's question in natural language.
    """
    if not isinstance(question, str) or not question.strip():
        return "ERROR: Please provide a question to search the knowledge base."
    if len(question) > 2000:
        return "ERROR: The question is too long. Please shorten it."

    # Imported lazily to keep tool discovery light and avoid import cycles.
    from src.rag import RagError, answer_question

    try:
        result = answer_question(question)
    except ValueError as exc:
        return f"ERROR: {exc}"
    except RagError as exc:
        return f"ERROR: The knowledge base could not answer the question: {exc}"

    if result.mode == "extractive" and not result.refused:
        prefix = (
            "[Offline extractive evidence: no LLM answer was generated. "
            "The sentences below are quoted from the retrieved pages.]\n\n"
        )
        return prefix + result.answer
    return result.answer


# The agent uses this list.  Keeping it in one place makes tool registration
# easy to test.
AGENT_TOOLS = [
    search_service_ticket,
    count_tickets_by_status,
    search_knowledge_base,
]
