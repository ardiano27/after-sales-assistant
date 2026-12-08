"""Grounded question answering over the Chroma index.

Primary path
------------
Retrieve chunks, ask the chat model to answer using **only** the numbered
evidence, and ask it to return the indices of the evidence it used.  The
application then builds the ``Sources`` block from Chroma metadata, so a model
cannot invent a filename or page number.

Offline path
------------
If no LLM key is configured, or the configured key is rejected/unreachable, the
application still retrieves evidence and returns a clearly labelled extractive
answer: the most relevant sentences quoted from the documents.  This is not
presented as an LLM answer.  It keeps the application demonstrable without a
key and makes the limitation visible instead of hiding it.

Refusal
-------
If relevance is too low, a required attribute (for example "default") is absent
from the evidence, or the model says the evidence is insufficient, the assistant
refuses instead of guessing.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field

from langchain_core.messages import HumanMessage, SystemMessage
from openai import (
    APIConnectionError,
    APIError,
    APITimeoutError,
    AuthenticationError,
    RateLimitError,
)
from pydantic import BaseModel, Field

from src.config import get_settings
from src.embeddings import resolve_provider
from src.ingest import RetrievedChunk, retrieve
from src.llm import (
    LLMNotConfiguredError,
    get_chat_model,
    llm_available,
    llm_runtime_status,
    llm_usable,
    mark_llm_failure,
    mark_llm_success,
)

logger = logging.getLogger(__name__)

REFUSAL_MESSAGE = (
    "I cannot answer this from the supplied documents. The knowledge base does "
    "not contain enough evidence to answer the question, so I will not guess. "
    "Please rephrase the question, or escalate to a human support agent if you "
    "need an authoritative answer."
)

SYSTEM_PROMPT = """You are a strict documentation question-answering assistant for the
SmartHub X2 after-sales support desk.

You receive a question and numbered evidence blocks extracted from the supplied
PDF documents.

Rules:
1. Use ONLY the numbered evidence. Never use outside knowledge.
2. Answer only when the evidence explicitly contains the answer. Related words
   are not enough. For example, evidence saying that a factory reset loses
   Wi-Fi names and passwords does NOT state a default Wi-Fi password; in that
   case the evidence is insufficient.
3. If the evidence is insufficient, set sufficient=false, leave used_sources
   empty, and give a short refusal. Do not guess or fill gaps.
4. If the evidence is sufficient, set sufficient=true, answer concisely from the
   evidence, and list the numbers of every evidence block you actually used in
   used_sources (for example [1, 3]).
5. Do not write a Sources section and do not invent filenames or page numbers.
   The application adds exact citations from metadata.
6. If the question is about a specific customer's ticket or account, do not
   answer it from these documents.
7. Write the answer in the same language as the question.
"""

# Attributes that a direct answer should actually mention.  The offline
# extractive fallback uses this as a conservative sufficiency guard; the LLM
# path already handles synonyms.
_ATTRIBUTE_TERMS = {
    "default",
    "password",
    "ssid",
    "price",
    "cost",
    "fee",
    "email",
    "phone",
    "address",
    "dimension",
    "weight",
    "temperature",
    "speed",
    "port",
    "warranty",
    "period",
    "code",
    "limit",
    "protocol",
    "version",
    "deductible",
    "refund",
    "goodwill",
}

_QUANTITY_RE = re.compile(
    r"\b\d+(?:\.\d+)?(?:\s+[a-z][a-z-]*){0,2}\s+(?:devices?|months?|years?|"
    r"working days?|days?|hours?|minutes?|met(?:re|er)s?|m|gb|mb|mbps|gbps|w|"
    r"eur|euros?|percent|%|ports|lan|wan|repairs?|contacts?|degrees?)\b",
    re.IGNORECASE,
)

_SECTION_HEADING_RE = re.compile(r"^\d+(?:\.\d+)+\s+[A-Z]")

_STOPWORDS = {
    "a", "an", "the", "is", "are", "was", "were", "be", "been", "being",
    "of", "to", "in", "on", "for", "with", "by", "at", "from", "and", "or",
    "but", "if", "then", "than", "that", "this", "these", "those", "it",
    "its", "as", "about", "into", "after", "before", "during", "under",
    "over", "between", "what", "which", "who", "whom", "whose", "when",
    "where", "why", "how", "does", "do", "did", "can", "could", "should",
    "would", "will", "shall", "may", "might", "must", "i", "we", "you",
    "he", "she", "they", "me", "us", "them", "my", "our", "your", "their",
    "please", "tell", "explain", "mean", "means", "there", "here", "also",
    "any", "all", "both", "each", "more", "most", "some", "such", "no",
    "not", "only", "own", "same", "so", "too", "very", "just", "now",
    "long", "number", "many", "much", "use", "used", "using", "get", "got",
    "have", "has", "had", "make", "made", "need", "want", "know", "give",
    "show", "find", "look", "support", "help", "question", "answer",
    "berapa", "apa", "apakah", "bagaimana", "cara", "yang", "dan", "atau",
    "untuk", "dari", "di", "ke", "pada", "dengan", "itu", "ini", "adalah",
    "harus", "bisa", "dapat", "saya", "kamu", "anda", "kami", "kita",
    "mereka", "dia", "tidak", "ya", "jika", "kalau", "mana", "kapan",
    "mengapa", "kenapa", "adakah", "tolong", "jelaskan", "artinya", "arti",
    "produk", "perangkat", "tiket",
}


class GroundedResponse(BaseModel):
    """Structured answer returned by the chat model."""

    sufficient: bool = Field(
        description="True only if the evidence explicitly answers the question."
    )
    answer: str = Field(description="Concise answer grounded in the evidence.")
    used_sources: list[int] = Field(
        default_factory=list,
        description="1-based evidence numbers actually used in the answer.",
    )


@dataclass(frozen=True)
class Source:
    """A citation shown to the user."""

    filename: str
    page: int
    doc_code: str
    relevance: float
    excerpt: str


@dataclass
class RagAnswer:
    """Final answer plus its evidence and generation mode."""

    answer: str
    sources: list[Source] = field(default_factory=list)
    refused: bool = False
    sufficient: bool = False
    mode: str = "extractive"  # "llm" or "extractive"
    reason: str = ""
    llm_error: str = ""
    retrieved_count: int = 0

    def citation_labels(self) -> list[str]:
        """Return ``filename — page N`` labels for the UI and tests."""
        return [f"{source.filename} - page {source.page}" for source in self.sources]


class RagError(RuntimeError):
    """Raised for an unexpected RAG failure."""


def _excerpt(text: str, limit: int = 420) -> str:
    compact = re.sub(r"\s+", " ", text).strip()
    if len(compact) <= limit:
        return compact
    return compact[: limit - 3].rstrip() + "..."


def _sources(chunks: list[RetrievedChunk], limit: int | None = None) -> list[Source]:
    selected = chunks if limit is None else chunks[:limit]
    seen: set[tuple[str, int, int]] = set()
    sources: list[Source] = []
    for chunk in selected:
        key = (chunk.source, chunk.page, chunk.chunk_index)
        if key in seen:
            continue
        seen.add(key)
        sources.append(
            Source(
                filename=chunk.source,
                page=chunk.page,
                doc_code=chunk.doc_code,
                relevance=round(chunk.relevance, 4),
                excerpt=_excerpt(chunk.content),
            )
        )
    return sources


def _format_evidence(chunks: list[RetrievedChunk]) -> str:
    blocks: list[str] = []
    for index, chunk in enumerate(chunks, start=1):
        blocks.append(
            f"[{index}] Source: {chunk.source} | Page: {chunk.page} "
            f"| Document: {chunk.doc_code}\n{chunk.content}"
        )
    return "\n\n".join(blocks)


def _valid_indices(indices: list[int], count: int) -> list[int]:
    valid: list[int] = []
    for value in indices:
        try:
            number = int(value)
        except (TypeError, ValueError):
            continue
        if 1 <= number <= count and number not in valid:
            valid.append(number)
    return valid


def _citation_block(sources: list[Source]) -> str:
    lines = ["**Sources**"]
    for source in sources:
        lines.append(f"- `{source.filename}` - page {source.page}")
    return "\n".join(lines)


def _with_citations(answer: str, sources: list[Source]) -> str:
    body = answer.strip()
    if not sources:
        return body
    # Remove a model-written Sources section if it ignored the instruction.
    marker = "\n**sources**"
    lowered = body.lower()
    if marker in lowered:
        body = body[: lowered.index(marker)].rstrip()
    return f"{body}\n\n{_citation_block(sources)}"


def _generate_grounded(
    question: str, chunks: list[RetrievedChunk], llm
) -> GroundedResponse:
    structured = llm.with_structured_output(GroundedResponse)
    prompt = (
        f"Question:\n{question}\n\n"
        f"Evidence:\n{_format_evidence(chunks)}\n\n"
        "Return the structured answer. Remember: used_sources must contain only "
        "the evidence numbers that directly support the answer."
    )
    result = structured.invoke(
        [SystemMessage(content=SYSTEM_PROMPT), HumanMessage(content=prompt)]
    )
    if isinstance(result, GroundedResponse):
        return result
    if isinstance(result, dict):
        return GroundedResponse(**result)
    raise RagError("The language model returned an unexpected answer format.")


def _tokenise(text: str) -> list[str]:
    normalised = re.sub(r"[-/]", "", text.lower())
    words = re.findall(r"[a-z0-9]+", normalised)
    tokens: list[str] = []
    for word in words:
        if word in _STOPWORDS:
            continue
        if len(word) <= 2 and not word.isdigit():
            continue
        if word.endswith("ies") and len(word) > 4:
            word = word[:-3] + "y"
        elif word.endswith("es") and len(word) > 4:
            word = word[:-2]
        elif word.endswith("s") and len(word) > 3:
            word = word[:-1]
        tokens.append(word)
    return tokens


def _sentence_rows(text: str) -> list[str]:
    rows: list[str] = []
    for line in text.split("\n"):
        for sentence in re.split(r"(?<=[.!?])\s+", line):
            cleaned = sentence.strip(" -")
            if len(cleaned) >= 12:
                rows.append(cleaned)
    return rows


def _extractive_answer(
    question: str, chunks: list[RetrievedChunk], threshold: float
) -> RagAnswer:
    """Build a conservative extractive answer from retrieved sentences."""
    query_tokens = set(_tokenise(question))
    if not query_tokens:
        return RagAnswer(
            answer=REFUSAL_MESSAGE,
            sources=_sources(chunks, 3),
            refused=True,
            sufficient=False,
            mode="extractive",
            reason="The question has no searchable content words.",
            retrieved_count=len(chunks),
        )

    context_tokens: set[str] = set()
    for chunk in chunks:
        if chunk.relevance >= threshold:
            context_tokens.update(_tokenise(chunk.content))

    coverage = len(query_tokens & context_tokens) / len(query_tokens)
    missing_attributes = sorted(
        term for term in query_tokens & _ATTRIBUTE_TERMS if term not in context_tokens
    )
    if coverage < 0.6 or missing_attributes:
        missing = ", ".join(sorted(query_tokens - context_tokens)) or "answer value"
        return RagAnswer(
            answer=REFUSAL_MESSAGE,
            sources=_sources(chunks, 3),
            refused=True,
            sufficient=False,
            mode="extractive",
            reason=(
                "The retrieved passages do not mention the required term(s): "
                f"{missing}. Offline evidence coverage was {coverage:.0%}."
            ),
            retrieved_count=len(chunks),
        )

    wants_number = bool(
        re.search(
            r"\b(how many|how long|maximum|minimum|how much|period|price|cost)\b",
            question,
            re.IGNORECASE,
        )
    )
    scored: list[tuple[float, int, int, str]] = []
    for chunk_rank, chunk in enumerate(chunks):
        if chunk.relevance < threshold:
            continue
        for row_rank, row in enumerate(_sentence_rows(chunk.content)):
            row_tokens = set(_tokenise(row))
            if not row_tokens:
                continue
            overlap = len(query_tokens & row_tokens)
            if overlap == 0:
                continue
            score = overlap / len(query_tokens)
            if query_tokens <= row_tokens:
                score += 0.15
            has_quantity = bool(_QUANTITY_RE.search(row)) and not _SECTION_HEADING_RE.match(row)
            if wants_number and has_quantity:
                score += 0.30
            # "Warranty period" questions should prefer a duration, not e.g. a
            # percentage or a version number.
            asks_duration = bool(
                re.search(r"\b(period|how long|duration|valid|coverage)\b", question, re.IGNORECASE)
            )
            if asks_duration and re.search(
                r"\b(months?|years?|days?|hours?|minutes?)\b", row, re.IGNORECASE
            ):
                score += 0.35
            if asks_duration and "date of purchase" in row.lower():
                score += 0.15
            # The standard warranty table on WAR-POL-211 page 1 is the
            # authoritative first answer; a plan-comparison row on page 4 is
            # only a secondary corroboration.
            if asks_duration and re.search(
                r"\bstandard\b.*\bwarranty\b|\bwarranty\b.*\bperiod\b",
                row,
                re.IGNORECASE,
            ):
                score += 0.20
            # Do not answer a base-warranty question with an extended-plan
            # clause unless the user asked about the extended plan.
            if not re.search(r"\bextended\b|\bplan\b|\badditional\b", question, re.IGNORECASE):
                if re.search(r"\b(extended|additional|plan)\b", row, re.IGNORECASE):
                    score -= 0.30
            if "care+" not in question.lower() and "care+" in row.lower():
                score -= 0.35
            # Unit-specific preference for "how many ports/devices" questions.
            if re.search(r"\bhow many\b.*\bports?\b", question, re.IGNORECASE):
                if re.search(
                    r"\b\d+(?:\s+[a-z][a-z-]*){0,2}\s+(?:wan|lan|ports)\b",
                    row,
                    re.IGNORECASE,
                ):
                    score += 0.25
            if re.search(r"\bhow many\b.*\bdevices?\b", question, re.IGNORECASE):
                if re.search(
                    r"\b\d+(?:\s+[a-z][a-z-]*){0,2}\s+devices?\b",
                    row,
                    re.IGNORECASE,
                ):
                    score += 0.25
            score -= chunk_rank * 0.01
            score -= row_rank * 0.001
            scored.append((score, chunk_rank, row_rank, row))

    # For "how many / how long / maximum" questions, prefer the sentence that
    # actually contains a quantity.  This is what makes the offline answer say
    # "24 months" or "64 devices" instead of quoting a heading.
    if wants_number:
        quantity_rows = [
            item
            for item in scored
            if _QUANTITY_RE.search(item[3])
            and not _SECTION_HEADING_RE.match(item[3])
        ]
        if quantity_rows:
            scored = quantity_rows

    scored.sort(key=lambda item: item[0], reverse=True)
    best_score = scored[0][0] if scored else 0.0
    relative_cutoff = max(0.25, best_score * 0.70)
    selected: list[str] = []
    selected_keys: set[str] = set()
    for score, _, _, row in scored:
        key = row.lower()
        if key in selected_keys:
            continue
        if score < relative_cutoff and selected:
            break
        selected_keys.add(key)
        selected.append(row)
        if len(selected) >= 3:
            break

    if not selected:
        return RagAnswer(
            answer=REFUSAL_MESSAGE,
            sources=_sources(chunks, 3),
            refused=True,
            sufficient=False,
            mode="extractive",
            reason="No retrieved sentence overlaps with the question.",
            retrieved_count=len(chunks),
        )

    supporting_order: list[int] = []
    for row in selected:
        for _, chunk_rank, _, candidate in scored:
            if candidate == row and chunk_rank not in supporting_order:
                supporting_order.append(chunk_rank)
                break
    sources = _sources(
        [chunks[index] for index in supporting_order if 0 <= index < len(chunks)],
        3,
    ) or _sources(chunks, 3)

    body = (
        "The supplied documents state:\n\n"
        + "\n".join(f"- {row}" for row in selected)
    )
    return RagAnswer(
        answer=_with_citations(body, sources),
        sources=sources,
        refused=False,
        sufficient=True,
        mode="extractive",
        reason="",
        retrieved_count=len(chunks),
    )


def _llm_error_is_recoverable(exc: Exception) -> bool:
    return isinstance(
        exc,
        (
            LLMNotConfiguredError,
            AuthenticationError,
            RateLimitError,
            APIConnectionError,
            APITimeoutError,
            APIError,
        ),
    )


def answer_question(
    question: str,
    k: int | None = None,
    llm=None,
    chunks: list[RetrievedChunk] | None = None,
) -> RagAnswer:
    """Answer a question from the supplied PDFs with page-level citations.

    Parameters
    ----------
    question:
        Natural-language question.
    k:
        Optional number of chunks to retrieve.
    llm:
        Optional chat model (used by tests).  When omitted, the configured model
        is used if a key exists.
    chunks:
        Optional pre-retrieved chunks (used by tests).
    """
    if not isinstance(question, str) or not question.strip():
        raise ValueError("Please type a question first.")
    question = question.strip()
    settings = get_settings()
    if len(question) > settings.max_question_chars:
        raise ValueError(
            f"The question is too long. Keep it under "
            f"{settings.max_question_chars} characters."
        )

    retrieved = chunks if chunks is not None else retrieve(question, k=k)
    settings = get_settings()
    if settings.min_relevance is not None:
        threshold = settings.min_relevance
    else:
        threshold = 0.22 if resolve_provider() == "local" else 0.30
    if not retrieved:
        return RagAnswer(
            answer=REFUSAL_MESSAGE,
            sources=[],
            refused=True,
            sufficient=False,
            mode="extractive",
            reason="No chunks were retrieved.",
            retrieved_count=0,
        )

    if max(chunk.relevance for chunk in retrieved) < threshold:
        return RagAnswer(
            answer=REFUSAL_MESSAGE,
            sources=_sources(retrieved, 3),
            refused=True,
            sufficient=False,
            mode="extractive",
            reason=(
                "The best retrieved passage was below the relevance threshold "
                f"({threshold:.2f})."
            ),
            retrieved_count=len(retrieved),
        )

    active_llm = llm
    llm_error = ""
    if active_llm is None and llm_usable():
        try:
            active_llm = get_chat_model()
        except LLMNotConfiguredError as exc:
            llm_error = str(exc)
            active_llm = None
    elif active_llm is None:
        status = llm_runtime_status()
        llm_error = status["message"] or (
            "No LLM API key is configured."
            if not llm_available()
            else "The LLM is currently unavailable."
        )

    if active_llm is not None:
        try:
            grounded = _generate_grounded(question, retrieved, active_llm)
        except Exception as exc:
            if not _llm_error_is_recoverable(exc):
                raise RagError(f"The answer model failed: {exc}") from exc
            logger.warning("LLM unavailable, using extractive fallback: %s", exc)
            llm_error = f"{type(exc).__name__}: {exc}"[:400]
            mark_llm_failure(llm_error)
        else:
            mark_llm_success()
            indices = _valid_indices(grounded.used_sources, len(retrieved))
            if not grounded.sufficient:
                return RagAnswer(
                    answer=REFUSAL_MESSAGE,
                    sources=_sources(
                        [retrieved[i - 1] for i in indices] if indices else retrieved,
                        3,
                    ),
                    refused=True,
                    sufficient=False,
                    mode="llm",
                    reason="The model judged the retrieved evidence insufficient.",
                    retrieved_count=len(retrieved),
                )
            if not indices:
                # A sufficient answer without evidence indices is not trusted.
                return RagAnswer(
                    answer=REFUSAL_MESSAGE,
                    sources=_sources(retrieved, 3),
                    refused=True,
                    sufficient=False,
                    mode="llm",
                    reason=(
                        "The model did not cite any evidence, so the answer was "
                        "rejected for safety."
                    ),
                    retrieved_count=len(retrieved),
                )
            used_chunks = [retrieved[i - 1] for i in indices]
            sources = _sources(used_chunks)
            return RagAnswer(
                answer=_with_citations(grounded.answer, sources),
                sources=sources,
                refused=False,
                sufficient=True,
                mode="llm",
                retrieved_count=len(retrieved),
            )

    fallback = _extractive_answer(question, retrieved, threshold)
    fallback.llm_error = llm_error or (
        "No LLM API key is configured."
        if not llm_available()
        else "The LLM could not be used."
    )
    return fallback
