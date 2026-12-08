"""Tests for PDF ingestion, Chroma retrieval and grounded answering."""

from __future__ import annotations

import pytest

from src.config import CHROMA_DIR
from src.ingest import (
    RetrievedChunk,
    build_vector_store,
    index_status,
    load_all_pages,
    retrieve,
    split_pages,
)
from src.rag import (
    GroundedResponse,
    RagAnswer,
    answer_question,
)


def test_all_three_pdfs_load() -> None:
    pages = load_all_pages()
    assert len(pages) == 18
    filenames = {page.metadata["source"] for page in pages}
    assert filenames == {
        "Product_Manual_SmartHub_X2__PRD-MAN-210.pdf",
        "Warranty_and_Service_Policy__WAR-POL-211.pdf",
        "Troubleshooting_Guide_and_FAQ__FAQ-TS-212.pdf",
    }
    for page in pages:
        assert 1 <= int(page.metadata["page"]) <= 6
        assert page.page_content.strip()
        assert page.metadata["doc_code"].count("-") == 2


def test_chunking_preserves_page_metadata() -> None:
    chunks = split_pages(load_all_pages())
    assert len(chunks) > 20
    for chunk in chunks:
        assert chunk.page_content.strip()
        assert chunk.metadata["source"].endswith(".pdf")
        assert 1 <= int(chunk.metadata["page"]) <= 6
        assert chunk.metadata["doc_code"]
        assert isinstance(chunk.metadata["chunk_index"], int)


def test_chroma_index_builds_and_persists() -> None:
    build_vector_store(force=False)
    status = index_status()
    assert status["built"] is True
    assert status["chunk_count"] > 20
    assert status["page_count"] == 18
    assert status["embedding_signature"].startswith("local:")
    assert CHROMA_DIR.exists()
    assert (CHROMA_DIR / "chroma.sqlite3").exists()


def test_retrieval_finds_warranty_page() -> None:
    chunks = retrieve("What is the warranty period of the gateway?", k=5)
    assert chunks
    assert chunks[0].relevance >= 0.5
    assert any(
        chunk.source == "Warranty_and_Service_Policy__WAR-POL-211.pdf"
        and chunk.page == 1
        for chunk in chunks
    )


def test_retrieval_finds_blink_code_page() -> None:
    chunks = retrieve("What does three short red blinks after a firmware update mean?", k=5)
    assert any(
        chunk.source == "Product_Manual_SmartHub_X2__PRD-MAN-210.pdf"
        and chunk.page == 5
        for chunk in chunks
    )


def test_offline_extractive_answer(monkeypatch) -> None:
    monkeypatch.setattr("src.rag.llm_usable", lambda: False)
    result = answer_question("What is the warranty period of the gateway?")
    assert result.mode == "extractive"
    assert result.refused is False
    assert "24 months" in result.answer
    assert any(
        source.filename == "Warranty_and_Service_Policy__WAR-POL-211.pdf"
        and source.page == 1
        for source in result.sources
    )
    assert "**Sources**" in result.answer


def test_refuses_default_wifi_password(monkeypatch) -> None:
    monkeypatch.setattr("src.rag.llm_usable", lambda: False)
    result = answer_question("What is the default Wi-Fi password?")
    assert result.refused is True
    assert "cannot answer" in result.answer.lower()
    assert result.sufficient is False


def test_refuses_question_with_no_evidence(monkeypatch) -> None:
    monkeypatch.setattr("src.rag.llm_usable", lambda: False)
    result = answer_question("What is the price of the SmartHub X2 in Japan?")
    assert result.refused is True


class _FakeStructuredLLM:
    """Minimal stand-in for a chat model with structured output."""

    def __init__(self, response: GroundedResponse) -> None:
        self.response = response

    def with_structured_output(self, schema):
        assert schema is GroundedResponse
        return self

    def invoke(self, messages):
        return self.response


def _chunk(
    content: str = "SmartHub gateway 24 months Date of purchase",
    source: str = "Warranty_and_Service_Policy__WAR-POL-211.pdf",
    page: int = 1,
) -> RetrievedChunk:
    return RetrievedChunk(
        content=content,
        source=source,
        page=page,
        doc_code="WAR-POL-211",
        distance=0.1,
        relevance=0.9,
        chunk_index=0,
    )


def test_grounded_answer_and_citations() -> None:
    llm = _FakeStructuredLLM(
        GroundedResponse(
            sufficient=True,
            answer="The standard warranty for the gateway is 24 months.",
            used_sources=[1],
        )
    )
    result = answer_question(
        "What is the warranty period of the gateway?",
        llm=llm,
        chunks=[_chunk()],
    )
    assert result.mode == "llm"
    assert result.refused is False
    assert "24 months" in result.answer
    assert result.sources[0].filename == "Warranty_and_Service_Policy__WAR-POL-211.pdf"
    assert result.sources[0].page == 1
    assert "`Warranty_and_Service_Policy__WAR-POL-211.pdf` - page 1" in result.answer


def test_citations_come_from_metadata_not_model_text() -> None:
    llm = _FakeStructuredLLM(
        GroundedResponse(
            sufficient=True,
            answer="The answer is 24 months (see invented.pdf page 99).",
            used_sources=[1],
        )
    )
    result = answer_question(
        "What is the warranty period?",
        llm=llm,
        chunks=[_chunk()],
    )
    assert [source.filename for source in result.sources] == [
        "Warranty_and_Service_Policy__WAR-POL-211.pdf"
    ]
    assert [source.page for source in result.sources] == [1]
    assert "`Warranty_and_Service_Policy__WAR-POL-211.pdf` - page 1" in result.answer


def test_model_refusal_is_honoured() -> None:
    llm = _FakeStructuredLLM(
        GroundedResponse(
            sufficient=False,
            answer="The documents do not state a default password.",
            used_sources=[],
        )
    )
    result = answer_question(
        "What is the default Wi-Fi password?",
        llm=llm,
        chunks=[_chunk()],
    )
    assert result.refused is True
    assert result.sufficient is False


def test_answer_without_valid_citation_is_rejected() -> None:
    llm = _FakeStructuredLLM(
        GroundedResponse(
            sufficient=True,
            answer="24 months.",
            used_sources=[99],
        )
    )
    result = answer_question(
        "What is the warranty period?",
        llm=llm,
        chunks=[_chunk()],
    )
    assert result.refused is True
    assert "cite any evidence" in result.reason.lower()


def test_invalid_question() -> None:
    with pytest.raises(ValueError):
        answer_question("   ")


def test_raganswer_citation_labels() -> None:
    result = RagAnswer(answer="x")
    assert result.citation_labels() == []
