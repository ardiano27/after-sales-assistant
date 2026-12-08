"""PDF ingestion, chunking and Chroma vector storage.

Pipeline
--------
1. Discover the original PDFs in the project root (they are never modified).
2. Extract text page by page with ``pypdf``.
3. Clean running headers/footers while keeping the content and page boundary.
4. Split each page into overlapping chunks; LangChain copies the metadata, so
   every chunk keeps ``source`` (filename) and ``page``.
5. Embed the chunks and persist them in a local Chroma collection.
6. Retrieve top-k chunks with cosine relevance.

The index manifest stores the embedding signature and PDF hashes.  If either
changes, the collection is rebuilt automatically instead of mixing vectors from
different embedding models.
"""

from __future__ import annotations

import gc
import hashlib
import json
import re
import shutil
from dataclasses import dataclass
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path

from langchain_chroma import Chroma
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter
from pypdf import PdfReader

from src.config import (
    CHROMA_DIR,
    COLLECTION_NAME,
    DOC_CODE_PATTERN,
    MANIFEST_PATH,
    PDF_DIR,
    get_settings,
)
from src.embeddings import (
    embedding_signature,
    get_embeddings,
    resolve_provider,
)

CHUNK_SIZE = 900
CHUNK_OVERLAP = 150
EMBED_BATCH_SIZE = 64

_HEADER_RE = re.compile(
    r"^[A-Z]+-[A-Z]+-\d+\s+\|\s+SIMULATED DATA", re.IGNORECASE
)
_FOOTER_RE = re.compile(
    r"^[A-Z]+-[A-Z]+-\d+\s+-\s+Page\s+\d+\s+of\s+\d+$", re.IGNORECASE
)
_HYPHEN_BREAK_RE = re.compile(r"(\w)-\n(\w)")


class IngestionError(RuntimeError):
    """Raised when a PDF cannot be read or the index cannot be built."""


@dataclass(frozen=True)
class RetrievedChunk:
    """A retrieved chunk plus its citation metadata and relevance."""

    content: str
    source: str
    page: int
    doc_code: str
    distance: float
    relevance: float
    chunk_index: int


def _doc_code(filename: str) -> str:
    match = re.search(DOC_CODE_PATTERN, filename)
    if match:
        return match.group(1)
    return Path(filename).stem


def discover_pdfs(pdf_dir: Path | str = PDF_DIR) -> list[Path]:
    """Return the supplied PDFs in a stable order."""
    folder = Path(pdf_dir)
    if not folder.exists():
        raise IngestionError(f"PDF folder does not exist: {folder}")
    pdfs = sorted(folder.glob("*.pdf"))
    if not pdfs:
        raise IngestionError(
            f"No PDF files found in {folder}. Keep the three supplied PDFs there."
        )
    return pdfs


def _clean_page_text(text: str) -> str:
    """Remove running headers/footers and normalise whitespace.

    The page number is kept in metadata, so dropping the printed footer does not
    lose citation information.
    """
    text = text.replace("\uf0b7", "- ").replace("\u2022", "- ")
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = _HYPHEN_BREAK_RE.sub(r"\1-\2", text)

    kept: list[str] = []
    for raw_line in text.split("\n"):
        line = re.sub(r"[ \t]+", " ", raw_line).strip()
        if not line:
            continue
        if _HEADER_RE.match(line) or _FOOTER_RE.match(line):
            continue
        kept.append(line)
    return "\n".join(kept).strip()


def load_pdf_pages(pdf_path: Path | str) -> list[Document]:
    """Extract one ``Document`` per PDF page with filename/page metadata."""
    path = Path(pdf_path)
    if not path.exists():
        raise IngestionError(f"PDF not found: {path}")
    if path.suffix.lower() != ".pdf":
        raise IngestionError(f"Not a PDF file: {path.name}")

    try:
        reader = PdfReader(str(path))
        if reader.is_encrypted:
            # The supplied PDFs are not encrypted; try an empty password to be
            # helpful rather than crashing with a cryptic error.
            reader.decrypt("")
        total_pages = len(reader.pages)
        pages: list[Document] = []
        for number, page in enumerate(reader.pages, start=1):
            try:
                raw = page.extract_text() or ""
            except Exception as exc:  # pypdf can raise for damaged pages
                raise IngestionError(
                    f"Could not extract page {number} of {path.name}: {exc}"
                ) from exc
            cleaned = _clean_page_text(raw)
            if not cleaned:
                raise IngestionError(
                    f"Page {number} of {path.name} has no extractable text. "
                    "This project expects the supplied text-based PDFs."
                )
            pages.append(
                Document(
                    page_content=cleaned,
                    metadata={
                        "source": path.name,
                        "page": number,
                        "total_pages": total_pages,
                        "doc_code": _doc_code(path.name),
                    },
                )
            )
    except IngestionError:
        raise
    except Exception as exc:
        raise IngestionError(f"Could not read {path.name}: {exc}") from exc

    if not pages:
        raise IngestionError(f"{path.name} contains no pages.")
    return pages


def load_all_pages(pdf_dir: Path | str = PDF_DIR) -> list[Document]:
    """Load every supplied PDF, page by page."""
    pages: list[Document] = []
    for pdf in discover_pdfs(pdf_dir):
        pages.extend(load_pdf_pages(pdf))
    return pages


def split_pages(
    pages: list[Document],
    chunk_size: int = CHUNK_SIZE,
    chunk_overlap: int = CHUNK_OVERLAP,
) -> list[Document]:
    """Split pages into overlapping chunks while preserving metadata."""
    if chunk_overlap >= chunk_size:
        raise ValueError("chunk_overlap must be smaller than chunk_size.")
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        separators=["\n\n", "\n", ". ", "; ", ", ", " "],
        keep_separator=False,
    )
    chunks = splitter.split_documents(pages)
    counters: dict[tuple[str, int], int] = {}
    for chunk in chunks:
        key = (chunk.metadata["source"], int(chunk.metadata["page"]))
        index = counters.get(key, 0)
        chunk.metadata["chunk_index"] = index
        counters[key] = index + 1
    return [chunk for chunk in chunks if chunk.page_content.strip()]


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _document_hashes() -> list[dict[str, object]]:
    return [
        {
            "filename": pdf.name,
            "sha256": _sha256(pdf),
            "pages": len(PdfReader(str(pdf)).pages),
        }
        for pdf in discover_pdfs()
    ]


def _read_manifest() -> dict[str, object] | None:
    if not MANIFEST_PATH.exists():
        return None
    try:
        return json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def _write_manifest(payload: dict[str, object]) -> None:
    MANIFEST_PATH.parent.mkdir(parents=True, exist_ok=True)
    temporary = MANIFEST_PATH.with_suffix(".tmp")
    temporary.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    temporary.replace(MANIFEST_PATH)


def _manifest_matches() -> bool:
    manifest = _read_manifest()
    if not manifest:
        return False
    if manifest.get("embedding_signature") != embedding_signature():
        return False
    if int(manifest.get("chunk_count", 0)) <= 0:
        return False
    try:
        if manifest.get("documents") != [
            {"filename": item["filename"], "sha256": item["sha256"], "pages": item["pages"]}
            for item in _document_hashes()
        ]:
            return False
    except Exception:
        return False
    return True


def _build_store(
    chunks: list[Document], embedding_function
) -> Chroma:
    CHROMA_DIR.mkdir(parents=True, exist_ok=True)
    store = Chroma(
        collection_name=COLLECTION_NAME,
        embedding_function=embedding_function,
        persist_directory=str(CHROMA_DIR),
        collection_metadata={"hnsw:space": "cosine"},
    )
    ids = [
        f"{chunk.metadata['doc_code']}-p{chunk.metadata['page']}-c{chunk.metadata['chunk_index']}"
        for chunk in chunks
    ]
    for start in range(0, len(chunks), EMBED_BATCH_SIZE):
        store.add_documents(
            documents=chunks[start:start + EMBED_BATCH_SIZE],
            ids=ids[start:start + EMBED_BATCH_SIZE],
        )
    return store


def build_vector_store(force: bool = False) -> Chroma:
    """Build or reuse the Chroma index.

    Only the generated ``data/chroma`` directory is deleted on a rebuild; the
    original PDFs in the project root are never touched.
    """
    if not force and _manifest_matches():
        return Chroma(
            collection_name=COLLECTION_NAME,
            embedding_function=get_embeddings(),
            persist_directory=str(CHROMA_DIR),
        )

    pages = load_all_pages()
    chunks = split_pages(pages)
    if not chunks:
        raise IngestionError("No text chunks were produced from the PDFs.")

    clear_vector_store_cache()
    gc.collect()
    shutil.rmtree(CHROMA_DIR, ignore_errors=True)
    CHROMA_DIR.mkdir(parents=True, exist_ok=True)

    provider = resolve_provider()
    try:
        store = _build_store(chunks, get_embeddings())
        signature = embedding_signature()
    except Exception as exc:
        # In auto mode, an expired/invalid OpenAI key or no network should not
        # make the whole application unusable.  Fall back to the offline
        # lexical embedding and record why.
        if provider == "openai" and get_settings().embedding_provider == "auto":
            from src.embeddings import force_local_embeddings

            reason = f"{type(exc).__name__}: {exc}"
            force_local_embeddings(
                "OpenAI embeddings were unavailable, so the offline embedding "
                f"was used instead ({reason})."
            )
            shutil.rmtree(CHROMA_DIR, ignore_errors=True)
            CHROMA_DIR.mkdir(parents=True, exist_ok=True)
            store = _build_store(chunks, get_embeddings())
            signature = embedding_signature()
        else:
            raise IngestionError(
                f"Could not build the Chroma index with the configured "
                f"embeddings: {exc}"
            ) from exc

    manifest = {
        "embedding_signature": signature,
        "collection": COLLECTION_NAME,
        "chunk_count": len(chunks),
        "page_count": len(pages),
        "documents": _document_hashes(),
        "created_at": datetime.now(timezone.utc).isoformat(),
        "chunk_size": CHUNK_SIZE,
        "chunk_overlap": CHUNK_OVERLAP,
    }
    _write_manifest(manifest)
    return store


@lru_cache(maxsize=1)
def get_vector_store() -> Chroma:
    """Return the cached Chroma store, building it on first use."""
    return build_vector_store(force=False)


def clear_vector_store_cache() -> None:
    """Clear the cached store so a rebuild can replace it safely."""
    get_vector_store.cache_clear()


def index_status() -> dict[str, object]:
    """Return index metadata without loading or building the collection."""
    manifest = _read_manifest()
    if not manifest:
        return {
            "built": False,
            "stale": False,
            "chunk_count": 0,
            "page_count": 0,
            "embedding_signature": None,
            "documents": [],
        }
    current_signature = embedding_signature()
    return {
        "built": True,
        "stale": manifest.get("embedding_signature") != current_signature,
        "chunk_count": int(manifest.get("chunk_count", 0)),
        "page_count": int(manifest.get("page_count", 0)),
        "embedding_signature": manifest.get("embedding_signature"),
        "documents": manifest.get("documents", []),
        "created_at": manifest.get("created_at"),
    }


def retrieve(
    question: str,
    k: int | None = None,
    store: Chroma | None = None,
) -> list[RetrievedChunk]:
    """Retrieve the top-k chunks for a question using cosine similarity."""
    if not isinstance(question, str) or not question.strip():
        raise ValueError("The question must be a non-empty string.")
    top_k = k if k is not None else get_settings().top_k
    if not 1 <= top_k <= 12:
        raise ValueError("k must be between 1 and 12.")

    active_store = store or get_vector_store()
    raw = active_store.similarity_search_with_score(question.strip(), k=top_k)
    results: list[RetrievedChunk] = []
    for document, distance in raw:
        distance_value = float(distance)
        # The collection uses cosine space, where distance is in [0, 2].
        relevance = max(0.0, min(1.0, 1.0 - distance_value))
        results.append(
            RetrievedChunk(
                content=document.page_content,
                source=str(document.metadata.get("source", "unknown")),
                page=int(document.metadata.get("page", 0)),
                doc_code=str(document.metadata.get("doc_code", "")),
                distance=distance_value,
                relevance=relevance,
                chunk_index=int(document.metadata.get("chunk_index", 0)),
            )
        )
    return results
