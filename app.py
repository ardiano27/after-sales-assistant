"""Streamlit interface for the After-Sales Support Assistant.

The UI is deliberately thin: every answer, citation and tool trace comes from
``src.chat_service``.  Nothing is hard-coded in the page, so what the user sees
is the real result of routing, retrieval and tool execution.

The visual layer is a pixel service-bench console defined in
``src.ui_theme``.  It only styles data that already exists; it never invents an
answer, a source or a ticket.

Run with:
    streamlit run app.py
"""

from __future__ import annotations

import json
from dataclasses import asdict

import streamlit as st

from src.chat_service import ChatResult, answer_chat, clear_chat_caches
from src.config import PDF_DIR, get_settings
from src.data_service import (
    DataError,
    InputValidationError,
    dataset_summary,
    filter_tickets,
    format_ticket,
    load_tickets,
    normalise_error_code,
    ticket_flags,
)
from src.embeddings import embedding_status
from src.ingest import (
    build_vector_store,
    clear_vector_store_cache,
    discover_pdfs,
    index_status,
    retrieve,
)
from src.llm import (
    clear_llm_cache,
    llm_available,
    llm_is_free_tier,
    llm_label,
    llm_provider_label,
    llm_runtime_status,
    reset_llm_runtime,
)
from src.rag import RagError, answer_question
from src.router import Route
from src.ui_theme import (
    chip,
    chip_row,
    doc_card,
    empty_state,
    esc,
    footer,
    inject_theme,
    note,
    pixel_gateway_svg,
    route_badge,
    section,
    source_cards,
    stat_bar,
    status_row,
    ticker,
)

st.set_page_config(
    page_title="After-Sales Support Assistant | SmartHub X2",
    page_icon="🛠️",
    layout="wide",
    initial_sidebar_state="expanded",
)

ROUTE_STYLE = {
    Route.SAFETY_ESCALATION.value: ("SAFETY", "red"),
    Route.HUMAN_HANDOFF.value: ("HANDOFF", "amber"),
    Route.TICKET_LOOKUP.value: ("TICKET", "cyan"),
    Route.TICKET_STATS.value: ("STATS", "cyan"),
    Route.KNOWLEDGE_BASE.value: ("DOCS", "lime"),
}

SUGGESTIONS = [
    "What is the warranty period of the gateway?",
    "What does three short red blinks after a firmware update mean?",
    "How many tickets are open and how many are in progress?",
    "What is the status of T-2025-1026?",
    "What is the default Wi-Fi password?",
]


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------
def _result_to_message(result: ChatResult) -> dict:
    """Convert a ChatResult into JSON-friendly session state."""
    return {
        "role": "assistant",
        "content": result.answer,
        "route": result.route.value,
        "route_label": result.route_label,
        "mode": result.mode,
        "refused": result.refused,
        "notice": result.notice,
        "llm_error": result.llm_error,
        "sources": [asdict(source) for source in result.sources],
        "trace": [asdict(execution) for execution in result.tool_trace],
    }


def _short_model(name: str, limit: int = 30) -> str:
    """Fit a model id into a chip without hiding the provider suffix."""
    if len(name) <= limit:
        return name
    return name[: limit - 8].rstrip(":/.-") + "…:free" if name.endswith(":free") else (
        name[: limit - 1] + "…"
    )


def _safe_total_tickets() -> str:
    try:
        return str(dataset_summary()["total"])
    except DataError:
        return "—"


def _llm_state() -> tuple[str, str]:
    """Return a (tone, label) pair for the sidebar status row."""
    if not llm_available():
        return "off", "NO KEY"
    if llm_runtime_status()["state"] == "failed":
        return "bad", "FAILED"
    return "ok", "READY"


def _render_sources(sources: list[dict], refused: bool = False) -> None:
    """Show filename, page, document code, score and a real excerpt.

    When the answer was refused these chunks were only considered as candidates
    and were *not* used to answer, so the panel says so explicitly.
    """
    if not sources:
        return
    if refused:
        label = f"EVIDENCE CONSIDERED // {len(sources)} — NOT USED TO ANSWER"
    else:
        label = f"SOURCES // {len(sources)} PASSAGES"
    with st.expander(label, expanded=True):
        if refused:
            st.caption(
                "The answer was refused. These are the nearest retrieved passages, "
                "shown for transparency only; none of them supports the requested fact."
            )
        st.markdown(
            source_cards(sources, refused=refused), unsafe_allow_html=True
        )


def _render_trace(trace: list[dict]) -> None:
    """Show the real tool name, arguments and output."""
    if not trace:
        return
    with st.expander(f"TOOL TRACE // {len(trace)} CALLS", expanded=False):
        for step, execution in enumerate(trace, start=1):
            name = execution.get("tool", "unknown")
            st.markdown(
                f'<div class="px-trace__tool">{step:02d} // {esc(name)}</div>',
                unsafe_allow_html=True,
            )
            st.caption("Arguments")
            st.code(
                json.dumps(execution.get("args", {}), ensure_ascii=False, indent=2),
                language="json",
            )
            st.caption("Output returned by the tool")
            st.code(execution.get("output") or "(no output)", language="text")


def _render_notice(message: dict) -> None:
    route = message.get("route", "")
    label, tone = ROUTE_STYLE.get(route, ("CHAT", "lime"))
    route_label = message.get("route_label", route)
    mode = message.get("mode", "")
    st.markdown(
        route_badge(route_label or label, mode, tone), unsafe_allow_html=True
    )
    if message.get("refused"):
        st.error(message.get("notice") or "The assistant refused to answer.")
    elif message.get("notice"):
        (st.warning if route in {"safety_escalation", "human_handoff"} else st.info)(
            message["notice"]
        )
    if message.get("llm_error"):
        st.caption(f"Model note: {message['llm_error']}")


def _init_state() -> None:
    if "messages" not in st.session_state:
        st.session_state.messages = []
    if "pending_prompt" not in st.session_state:
        st.session_state.pending_prompt = ""


def _run_chat(prompt: str) -> None:
    """Execute one turn and persist the result."""
    st.session_state.messages.append({"role": "user", "content": prompt})
    history = [
        {"role": item["role"], "content": item["content"]}
        for item in st.session_state.messages[-7:-1]
        if item.get("role") in {"user", "assistant"}
    ]
    try:
        with st.spinner("Routing the question, retrieving evidence and running tools…"):
            result = answer_chat(prompt, history=history)
        st.session_state.messages.append(_result_to_message(result))
    except Exception as exc:  # the UI must stay usable even on an unexpected error
        st.session_state.messages.append(
            {
                "role": "assistant",
                "content": (
                    "Something went wrong while handling that request. "
                    "The error was logged by the application.\n\n"
                    f"`{type(exc).__name__}: {exc}`"
                ),
                "route": "error",
                "route_label": "Unexpected error",
                "mode": "error",
                "refused": True,
                "notice": "Unexpected application error.",
                "sources": [],
                "trace": [],
            }
        )


# ---------------------------------------------------------------------------
# Hero and sidebar
# ---------------------------------------------------------------------------
def _render_hero(settings) -> None:
    status = index_status()
    embeddings = embedding_status()
    tone, state = _llm_state()
    provider = llm_provider_label()
    model = _short_model(llm_label()) if llm_available() else "offline fallback"

    with st.container(key="px-hero"):
        st.markdown(
            '<div class="px-kicker">UNIT SHX2 // AFTER-SALES SERVICE TERMINAL</div>',
            unsafe_allow_html=True,
        )
        intro, art = st.columns([1.7, 0.55], gap="large", vertical_alignment="center")
        with intro:
            st.title("After-Sales Support Assistant")
            st.markdown(
                '<p class="px-lede">A grounded support console for the SmartHub X2 '
                "home gateway. Answers are retrieved from the supplied handbooks, "
                "ticket questions execute real tools over the CSV, safety reports "
                "escalate immediately, and every citation stays inspectable.</p>",
                unsafe_allow_html=True,
            )
            st.markdown(
                chip_row(
                    [
                        chip("LINK", f"{provider} · {state}", tone),
                        chip("MODEL", model, "cyan"),
                        chip("EMBED", str(embeddings["provider"]), "lime"),
                        chip(
                            "INDEX",
                            f"{status.get('chunk_count', 0)} chunks",
                            "cyan",
                        ),
                    ]
                ),
                unsafe_allow_html=True,
            )
        with art:
            st.markdown(pixel_gateway_svg(), unsafe_allow_html=True)

        st.markdown(
            ticker(
                [
                    ("DOCS", f"{len(discover_pdfs(PDF_DIR))} PDFs"),
                    ("PAGES", status.get("page_count", 0)),
                    ("CHUNKS", status.get("chunk_count", 0)),
                    ("TICKETS", _safe_total_tickets()),
                    ("TOP-K", settings.top_k),
                    ("TIMEOUT", f"{settings.request_timeout:g}s"),
                ]
            ),
            unsafe_allow_html=True,
        )


def _render_sidebar() -> None:
    settings = get_settings()
    with st.sidebar:
        st.markdown(
            '<div class="px-side-brand">SMARTHUB<span>X2</span></div>'
            '<div class="px-side-sub">SUPPORT DESK // SIMULATED TRAINING DATA</div>',
            unsafe_allow_html=True,
        )

        tone, state = _llm_state()
        embeddings = embedding_status()
        index = index_status()
        free_tier = llm_is_free_tier() and llm_available()

        st.markdown(
            '<div class="px-status__label">SYSTEM TELEMETRY</div>'
            + status_row("Chat link", state, tone)
            + status_row("Provider", llm_provider_label(), "ok" if llm_available() else "off")
            + status_row(
                "Plan", "FREE TIER" if free_tier else ("KEYED" if llm_available() else "OFFLINE"),
                "ok" if free_tier else ("warn" if llm_available() else "off"),
            )
            + status_row("Embeddings", str(embeddings["provider"]), "ok")
            + status_row(
                "Chroma",
                f"{index.get('chunk_count', 0)} chunks / {index.get('page_count', 0)} pages"
                if index.get("built")
                else "NOT BUILT",
                "ok" if index.get("built") else "warn",
            )
            + status_row("Top-k", str(settings.top_k), "ok"),
            unsafe_allow_html=True,
        )

        runtime = llm_runtime_status()
        if llm_available():
            if runtime["state"] == "failed":
                st.error(f"LLM unavailable\n\n{runtime['message']}")
            else:
                st.caption(f"Actively configured model: `{llm_label()}`")
        else:
            st.markdown(
                note(
                    "<b>No chat key yet.</b> Copy <code>.env.example</code> to "
                    "<code>.env</code>, add a free <b>OPENROUTER_API_KEY</b>, then "
                    "restart. Document answers use the clearly labelled offline "
                    "extractive mode until then."
                ),
                unsafe_allow_html=True,
            )

        if embeddings.get("fallback_reason"):
            st.warning(str(embeddings["fallback_reason"]))
        if index.get("stale"):
            st.warning(
                "The index signature differs from the active embedding "
                "configuration; it will be rebuilt on first use."
            )

        st.markdown('<div class="px-rule"></div>', unsafe_allow_html=True)
        if st.button("Clear chat", width="stretch", key="sidebar_clear"):
            st.session_state.messages = []
            st.rerun()
        if st.button("Rebuild index", width="stretch", key="sidebar_rebuild"):
            with st.spinner("Rebuilding Chroma from the original PDFs…"):
                clear_vector_store_cache()
                clear_chat_caches()
                build_vector_store(force=True)
            st.success("Index rebuilt.")
            st.rerun()
        if llm_available():
            if st.button("Retry LLM link", width="stretch", key="sidebar_retry"):
                reset_llm_runtime()
                clear_llm_cache()
                st.success("The next question will try the live model again.")
                st.rerun()

        st.markdown('<div class="px-rule"></div>', unsafe_allow_html=True)
        st.caption(
            "Tickets come only from `service_tickets.csv`. Documents come only "
            "from the three supplied PDFs. Nothing is invented."
        )
        st.markdown(
            note(
                "<b>Free-tier note.</b> OpenRouter free models share a global "
                "rate limit. If one is busy, the configured fallback models are "
                "tried automatically."
            ),
            unsafe_allow_html=True,
        )


# ---------------------------------------------------------------------------
# Chat tab
# ---------------------------------------------------------------------------
def _render_chat() -> None:
    st.markdown(
        section("01", "Support console", "route → retrieve → answer → cite"),
        unsafe_allow_html=True,
    )
    st.caption(
        "Document questions are answered with page citations, ticket questions "
        "run real tools over the CSV, safety reports escalate immediately, and "
        "human-only requests are handed off."
    )

    if not st.session_state.messages:
        st.markdown(
            empty_state(
                "Console idle",
                "Ask a question below or load one of the example prompts. The tool "
                "trace and source pages are shown under every answer.",
                "[>_]",
            ),
            unsafe_allow_html=True,
        )
        columns = st.columns(2)
        for index, suggestion in enumerate(SUGGESTIONS):
            with columns[index % 2]:
                if st.button(
                    suggestion, key=f"suggestion_{index}", width="stretch"
                ):
                    st.session_state.pending_prompt = suggestion
                    st.rerun()

    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            if message["role"] == "assistant":
                _render_notice(message)
            st.markdown(message["content"])
            if message["role"] == "assistant":
                _render_sources(
                    message.get("sources", []), refused=bool(message.get("refused"))
                )
                _render_trace(message.get("trace", []))

    prompt = st.chat_input(
        "Ask about the SmartHub X2 or a service ticket…", key="chat_input"
    )
    if not prompt and st.session_state.pending_prompt:
        prompt = st.session_state.pending_prompt
        st.session_state.pending_prompt = ""

    if prompt:
        _run_chat(prompt)
        st.rerun()


# ---------------------------------------------------------------------------
# Knowledge-base tab
# ---------------------------------------------------------------------------
def _render_knowledge_base() -> None:
    st.markdown(
        section("02", "Knowledge base", "PDF → chunk → embed → Chroma"),
        unsafe_allow_html=True,
    )
    st.caption(
        "The three supplied PDFs are extracted page by page, split into chunks, "
        "embedded and stored in Chroma. The original PDFs are never modified."
    )

    status = index_status()
    columns = st.columns(4)
    columns[0].metric("Documents", f"{len(discover_pdfs(PDF_DIR))} PDFs")
    columns[1].metric("Pages", status.get("page_count", 0))
    columns[2].metric("Chunks", status.get("chunk_count", 0))
    columns[3].metric("Embedding", str(embedding_status()["provider"]))

    with st.form("kb_form"):
        question = st.text_input(
            "Ask a document question",
            placeholder="What is the warranty period of the gateway?",
            key="kb_question",
        )
        submitted = st.form_submit_button(
            "Search and answer", type="primary", key="kb_submit"
        )

    if submitted:
        if not question.strip():
            st.error("Please type a question first.")
        else:
            try:
                with st.spinner("Retrieving evidence and generating an answer…"):
                    result = answer_question(question)
            except (ValueError, RagError) as exc:
                st.error(f"The knowledge-base search failed: {exc}")
            else:
                if result.refused:
                    st.error(result.answer)
                else:
                    st.markdown(result.answer)
                st.caption(
                    f"Mode: `{result.mode}` · retrieved chunks: "
                    f"{result.retrieved_count} · refused: {result.refused}"
                )
                if result.reason:
                    st.info(result.reason)
                if result.llm_error:
                    st.warning(result.llm_error)
                _render_sources(
                    [asdict(source) for source in result.sources],
                    refused=result.refused,
                )
                if result.sources:
                    st.dataframe(
                        [
                            {
                                "Document": source.filename,
                                "Page": source.page,
                                "Code": source.doc_code,
                                "Relevance": source.relevance,
                                "Excerpt": source.excerpt,
                            }
                            for source in result.sources
                        ],
                        width="stretch",
                        hide_index=True,
                    )

    st.markdown('<div class="px-rule"></div>', unsafe_allow_html=True)
    st.markdown("#### Retrieved evidence explorer")
    st.caption(
        "This panel shows the raw retrieval result, including the score, so the "
        "evidence behind an answer can be inspected."
    )
    with st.form("retrieval_form"):
        query = st.text_input(
            "Search the index without generating an answer",
            placeholder="three short red blinks",
            key="kb_query",
        )
        search = st.form_submit_button("Retrieve chunks", key="kb_retrieve")
    if search:
        if not query.strip():
            st.error("Please type a search phrase.")
        else:
            try:
                chunks = retrieve(query, k=5)
            except Exception as exc:
                st.error(f"Retrieval failed: {exc}")
            else:
                if not chunks:
                    st.warning("No chunks were retrieved.")
                for chunk in chunks:
                    with st.expander(
                        f"{chunk.source} — page {chunk.page} · "
                        f"relevance {chunk.relevance:.3f}"
                    ):
                        st.write(chunk.content)

    st.markdown('<div class="px-rule"></div>', unsafe_allow_html=True)
    st.markdown("#### Indexed documents")
    for path in discover_pdfs(PDF_DIR):
        st.markdown(
            doc_card(path.name, path.stat().st_size), unsafe_allow_html=True
        )


# ---------------------------------------------------------------------------
# Tickets tab
# ---------------------------------------------------------------------------
def _render_tickets() -> None:
    st.markdown(
        section("03", "Service tickets", "read-only CSV ledger"),
        unsafe_allow_html=True,
    )
    try:
        summary = dataset_summary()
        tickets = load_tickets()
    except DataError as exc:
        st.error(str(exc))
        return

    counts = summary["status_counts"]
    columns = st.columns(5)
    columns[0].metric("Total", summary["total"])
    columns[1].metric("Open", counts["Open"])
    columns[2].metric("In progress", counts["In progress"])
    columns[3].metric("Closed", counts["Closed"])
    columns[4].metric("Active", counts["Active"])

    st.markdown(
        stat_bar(counts, summary["total"]), unsafe_allow_html=True
    )
    st.caption(
        "Source: `service_tickets.csv` (read-only). Empty and `N/A` error codes "
        "both mean “no usable code recorded”."
    )

    status_filter = st.selectbox(
        "Filter by status",
        ["all", "Open", "In progress", "Closed"],
        index=0,
        key="ticket_status_filter",
    )
    try:
        visible = filter_tickets(status_filter)
    except InputValidationError as exc:
        st.error(str(exc))
        visible = tickets

    st.dataframe(
        [
            {
                "Ticket": ticket.ticket_id,
                "Product": ticket.product,
                "Serial": ticket.serial_number,
                "Error code": normalise_error_code(ticket.error_code) or "—",
                "Symptom": ticket.symptom,
                "Status": ticket.status,
                "Resolution": ticket.resolution or "—",
                "Closed": ticket.closed_date or "—",
            }
            for ticket in visible
        ],
        width="stretch",
        hide_index=True,
    )

    st.markdown('<div class="px-rule"></div>', unsafe_allow_html=True)
    st.markdown("#### Look up one ticket")
    with st.form("ticket_form"):
        identifier = st.text_input(
            "Ticket ID or serial number",
            placeholder="T-2025-1026 or SHX2-24-008731",
            key="ticket_identifier",
        )
        lookup = st.form_submit_button(
            "Look up", type="primary", key="ticket_lookup"
        )
    if lookup:
        if not identifier.strip():
            st.error("Please type a ticket ID or serial number.")
        else:
            matches = [
                ticket
                for ticket in tickets
                if ticket.ticket_id.casefold() == identifier.strip().casefold()
                or ticket.serial_number.casefold() == identifier.strip().casefold()
            ]
            if not matches:
                st.warning(
                    f"No ticket matches `{identifier.strip()}`. No record was "
                    "invented. Check the identifier and try again."
                )
            for ticket in matches:
                st.code(format_ticket(ticket), language="text")
                flags = ticket_flags(ticket)
                for flag in flags:
                    if flag.startswith("SAFETY"):
                        st.error(flag)
                    elif flag.startswith(("REFUND", "GOODWILL", "WARRANTY")):
                        st.warning(flag)
                    else:
                        st.info(flag)

    st.markdown('<div class="px-rule"></div>', unsafe_allow_html=True)
    st.markdown("#### Data-quality checks")
    left, right = st.columns(2)
    with left:
        st.write(
            f"**Rows without a usable error code:** "
            f"{len(summary['missing_error_code_ids'])}"
        )
        st.caption(", ".join(summary["missing_error_code_ids"]))
    with right:
        st.write(f"**Safety-related tickets:** {len(summary['safety_ids'])}")
        st.caption(", ".join(summary["safety_ids"]))
    st.write("**Active tickets:** " + ", ".join(summary["active_ids"]))


# ---------------------------------------------------------------------------
# About tab
# ---------------------------------------------------------------------------
def _render_about() -> None:
    st.markdown(
        section("04", "System notes", "what is real, what is simulated"),
        unsafe_allow_html=True,
    )
    st.markdown(
        """
**Pipeline**

1. `src/router.py` classifies each question deterministically: safety,
   human handoff, ticket lookup, ticket statistics, or knowledge base.
2. Ticket questions run `create_agent` with three `@tool` functions. The agent
   reads `service_tickets.csv` on every call; the UI shows the tool name,
   arguments and raw output.
3. Document questions go straight to `src/rag.py`. PDFs are extracted with
   `pypdf`, split into page-tagged chunks, embedded and stored in Chroma. The
   answer is generated only from retrieved evidence and the Sources block is
   assembled from Chroma metadata, never from model text.
4. Safety reports and human-only actions use fixed policy text backed by real
   page excerpts. They never fall through to ordinary troubleshooting.

**Module coverage**

| Module | Implementation |
|---|---|
| A — Tool calling | `src/tools.py`, `src/agent.py` (`create_agent`) |
| B — RAG | `src/ingest.py`, `src/rag.py`, Chroma |
| C — LangGraph | Intentionally not implemented (no graph/state authored; transitive package only) |
| D — Streamlit | `app.py` + `src/ui_theme.py` |

**Honest limitations**

- The chat model is a **free OpenRouter model** (`nvidia/nemotron-3.5-super-vl:free`
  by default) with two free fallbacks. Free models are rate-limited and can be
  unavailable; the app then falls back to a clearly labelled offline extractive
  answer instead of inventing one.
- Native OpenAI remains supported through `OPENAI_API_KEY` when present.
- The offline embedding uses Chroma's ONNX MiniLM model. If that model cannot
  be loaded, a lexical hash fallback is used and reported in the sidebar.
- Ticket data and PDFs are simulated training data supplied with the task.
"""
    )
    settings = get_settings()
    st.markdown(
        chip_row(
            [
                chip("PROVIDER", llm_provider_label(), "lime"),
                chip("MODEL", _short_model(llm_label()), "cyan"),
                chip("TOP-K", str(settings.top_k), "amber"),
                chip(
                    "MAX QUESTION",
                    f"{settings.max_question_chars} chars",
                    "amber",
                ),
            ]
        ),
        unsafe_allow_html=True,
    )
    st.caption(
        f"Provider: `{settings.llm_provider}` · model: `{llm_label()}` · "
        f"timeout: {settings.request_timeout:g}s"
    )


# ---------------------------------------------------------------------------
# Page
# ---------------------------------------------------------------------------
def main() -> None:
    _init_state()
    inject_theme()
    _render_hero(get_settings())
    _render_sidebar()

    chat_tab, kb_tab, tickets_tab, about_tab = st.tabs(
        ["▚ Chat", "◫ Knowledge base", "▤ Tickets", "≡ About"]
    )
    with chat_tab:
        _render_chat()
    with kb_tab:
        _render_knowledge_base()
    with tickets_tab:
        _render_tickets()
    with about_tab:
        _render_about()

    st.markdown(
        footer(
            "SMARTHUB X2 // AFTER-SALES SUPPORT ASSISTANT · GROUNDED ANSWERS · "
            "REAL TOOLS · NO INVENTED DATA"
        ),
        unsafe_allow_html=True,
    )


if __name__ == "__main__":
    main()
