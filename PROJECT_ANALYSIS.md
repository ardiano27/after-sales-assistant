# Project Analysis — After-Sales Support Assistant

**Project:** After-Sales Support Assistant for the SmartHub X2 home gateway
**Type:** Individual university final project (Python Agent Application)
**Analysis date:** 2 December 2026

---

## 0. Sources inspected before any code was written

| Source | Type | Status | Notes |
|---|---|---|---|
| `README.md` (teacher-provided) | Authoritative requirements / dataset guide | Read in full (45 lines) | Preserved unchanged as `TEACHER_README.md`; the deliverable `README.md` is a new English document |
| `Product_Manual_SmartHub_X2__PRD-MAN-210.pdf` | 6-page knowledge base document | Read in full, every page | Text extractable with `pypdf`; no OCR needed |
| `Warranty_and_Service_Policy__WAR-POL-211.pdf` | 6-page knowledge base document | Read in full, every page | Text extractable with `pypdf` |
| `Troubleshooting_Guide_and_FAQ__FAQ-TS-212.pdf` | 6-page knowledge base document | Read in full, every page | Text extractable with `pypdf` |
| `service_tickets.csv` | Operational dataset | Read in full (35 data rows + header) | UTF-8, quoted fields, empty and `N/A` values present |
| `test.py` | Empty placeholder file | Inspected | 0 bytes; no teacher tests were supplied |
| Master Development Prompt V2 | Task sheet (supplied in the request, not as a separate file) | Read in full | Used as the assignment brief; no other task-sheet file exists in the folder |

**Important observation:** the folder does **not** contain a separate "official final project task sheet" file. The only teacher-provided requirement document in the folder is `README.md`. The Master Development Prompt V2 therefore acts as the task sheet. This is recorded here so the traceability is honest.

**Conflict and resolution:** the task sheet asks to "create or update README.md" as the official English deliverable, while the strict rules say "never delete original teacher-provided files." Both are satisfied by:
1. copying the teacher's original file to `TEACHER_README.md` (byte-for-byte preservation), and
2. writing a new `README.md` that is the official English deliverable and repeats the original dataset facts.

No PDF or CSV file is modified at any point.

---

## A. Assignment requirements (as actually stated)

The assignment is an individual Python Agent Application with three possible modules. The selected scope is:

- **Module A — Tool Calling (mandatory).** At least two custom Python tools built with `@tool`, agent built with `create_agent`, input validation, friendly errors, and a real user request that triggers a real tool call over the real CSV.
- **Module B — Knowledge Base Q&A / RAG (mandatory).** Load the three PDFs, extract text, chunk, embed, store in **Chroma**, retrieve, generate an answer grounded in retrieved evidence, show **filename + page** for every answer, and refuse when evidence is insufficient.
- **Module D — Streamlit UI (mandatory).** A working interface that executes the real agent/RAG logic, shows sources and tool traces, and handles errors.
- **Module C — LangGraph stateful workflow (optional).** **Not implemented.** The task sheet explicitly permits skipping it. Modules A, B and D are the priority; adding C would increase complexity without strengthening the demonstrated capabilities.

Additional mandatory deliverables:
- English `README.md` with setup, API key configuration, run command, implemented modules, and at least two reproducible input → output examples.
- A five-minute English PowerPoint with real screenshots and speaker notes.
- Automated tests that are actually executed.
- Indonesian `BACA.md` learning documentation.
- Internal `FINAL_REPORT.md`.

## B. Project purpose

Build a support assistant that a first-line after-sales agent (or a customer) can use to:
1. Look up a real service ticket by ticket ID or serial number.
2. Count tickets by status, correctly treating `Open` and `In progress` as separate active states.
3. Answer product, warranty, troubleshooting and policy questions using only the three supplied PDFs, with page-level citations.
4. Refuse to answer when the documents do not contain the answer.
5. Escalate safety-critical cases (smoke, burning smell, liquid) immediately instead of giving ordinary troubleshooting advice.

The application must be small enough for one student to explain every function, but real enough that the agent actually calls tools and the RAG pipeline actually retrieves from Chroma.

## C. Intended users

| User | Need |
|---|---|
| First-line support agent | Fast ticket lookup, status counts, policy answers with citations |
| Customer / student demonstrator | Ask natural-language questions and see grounded evidence |
| Lecturer / examiner | Verify that tool calls, retrieval, citations and refusal are genuine |
| Individual developer (student) | Understand, run, test and modify the code independently |

The interface is a local demonstration tool, not a production multi-user system. There is no login, no customer database, and no write-back to a ticketing platform.

## D. Functional requirements

### D1. Module A — Tool calling
- FR-A1: Define at least two custom tools with the LangChain `@tool` decorator.
- FR-A2: `search_service_ticket(identifier)` searches the real `service_tickets.csv` by exact ticket ID or serial number.
- FR-A3: `count_tickets_by_status(status)` counts real CSV records and distinguishes `Open`, `In progress` and `Closed`.
- FR-A4: Both tools validate input and return friendly, non-crashing error messages.
- FR-A5: Build the agent with `create_agent` and a real chat model.
- FR-A6: A realistic request (e.g. "Show ticket T-2025-1026") must cause an actual tool call.
- FR-A7: The UI must display tool name, arguments and tool output as execution evidence.
- FR-A8: Missing information must never be invented; unknown IDs return "not found" plus the expected format.

### D2. Module B — RAG
- FR-B1: Load all three PDFs from the project folder, without renaming them.
- FR-B2: Extract text page by page.
- FR-B3: Preserve `source` (original filename) and `page` metadata through chunking.
- FR-B4: Split text into overlapping chunks with a documented strategy.
- FR-B5: Generate embeddings and persist chunks in a **Chroma** collection.
- FR-B6: Retrieve top-k relevant chunks for a question.
- FR-B7: Generate an answer using only retrieved evidence.
- FR-B8: Every answer displays the source filename and page number.
- FR-B9: If evidence is insufficient, return a clear refusal instead of guessing.
- FR-B10: Show retrieved evidence and relevance scores in the UI.
- FR-B11: Rebuild the index without deleting the original PDFs.

### D3. Routing
- FR-R1: Distinguish document questions, CSV/ticket questions, insufficient-evidence questions, and human-escalation questions.
- FR-R2: Send CSV questions to the tool-calling agent; send document questions to RAG.
- FR-R3: Detect safety language (smoke, burning smell, liquid) before any other route and escalate immediately.
- FR-R4: Detect requests that require a human action (refund approval, complaint, account change) and hand off instead of pretending to execute them.

### D4. Data processing
- FR-D1: Read `service_tickets.csv` as the single source of ticket truth; never hardcode ticket records.
- FR-D2: Handle empty values, `N/A`, and surrounding whitespace safely.
- FR-D3: Treat an empty error code as "not recorded", **not** as fault code or as an error.
- FR-D4: Correctly report 35 tickets, 5 Open, 3 In progress, 27 Closed.
- FR-D5: Flag T-2025-1026 (burning smell, open) as immediate P1 escalation.
- FR-D6: Surface T-2025-1012 (third repair → refund) and T-2025-1031 (second goodwill request refused).
- FR-D7: Never modify the original CSV.

### D5. Interface
- FR-U1: Streamlit app launches locally and is interactive.
- FR-U2: Chat interface that runs the real routing/agent/RAG code.
- FR-U3: Dedicated knowledge-base Q&A view.
- FR-U4: Ticket lookup view.
- FR-U5: Ticket statistics view.
- FR-U6: Source panel with filename, page, score and excerpt.
- FR-U7: Tool execution trace panel.
- FR-U8: Visible error, refusal and escalation states.
- FR-U9: Clear status of configuration (LLM key present or missing).

### D6. Documentation and deliverables
- FR-DOC1: English `README.md` with all teacher-required sections and ≥2 reproducible examples.
- FR-DOC2: Indonesian `BACA.md` with code-accurate explanations and ≥15 Q&A.
- FR-DOC3: Five-minute English PowerPoint with real screenshots and speaker notes.
- FR-DOC4: `FINAL_REPORT.md` with actual test results and limitations.
- FR-DOC5: `.env.example` with placeholders only; no real key committed.

## E. Non-functional requirements

| ID | Requirement | How it is addressed |
|---|---|---|
| NFR-1 | Correctness over feature count | Deterministic routing for safety; validated tool outputs; citations built from retrieved metadata, not generated by the model |
| NFR-2 | Reliability | Friendly errors, input validation, tests, index manifest, fallback embedding provider |
| NFR-3 | Maintainability | Small modules, type hints, docstrings, no unnecessary abstractions |
| NFR-4 | Testability | Pure data functions, mocked LLM tests, live tests separated, Streamlit `AppTest` smoke test |
| NFR-5 | Security / secrets | Key only from environment or `.env`; `.env` gitignored; `.env.example` contains placeholders |
| NFR-6 | Privacy | No customer data leaves the machine except the question/evidence sent to the configured LLM API; documented |
| NFR-7 | Performance | 35 CSV rows and 18 PDF pages; local Chroma; index cached; no database server |
| NFR-8 | Usability | Clean Streamlit layout, examples, visible evidence, clear refusal/escalation wording |
| NFR-9 | Academic integrity | No fabricated tickets, no hardcoded answers, no fake retrieval, no fake test results |
| NFR-10 | Portability | Windows-first instructions; standard Python/pip; Python 3.11+ recommended, tested on 3.14 |

## F. Teacher-provided data (verified)

### F1. PDF corpus
Each PDF has **6 pages**, 18 pages total, and is marked "SIMULATED DATA - FOR TRAINING ONLY".

| File | Code | Content relevant to tests |
|---|---|---|
| `Product_Manual_SmartHub_X2__PRD-MAN-210.pdf` | PRD-MAN-210 | Warranty is not here; LED behaviour p.2/p.5; three short red blinks = corrupted firmware image, recovery mode p.5; specs p.3; ports p.4; accessories p.6 |
| `Warranty_and_Service_Policy__WAR-POL-211.pdf` | WAR-POL-211 | 24-month gateway warranty p.1; exclusions p.2; return/repair/refund p.3; plans p.4; spare parts p.5; escalation, goodwill, refund rules p.6 |
| `Troubleshooting_Guide_and_FAQ__FAQ-TS-212.pdf` | FAQ-TS-212 | Error codes E-01…E-07 p.1; symptom troubleshooting p.2; FAQ/contact p.3; E-08…E-12 p.4; network/smart-home p.5; support channels and stop/escalate rule p.6 |

There is **no page stating a default Wi-Fi password**. The only password statement is that a factory reset loses Wi-Fi names and passwords (PRD-MAN-210 p.2). This is related but does not answer "what is the default password", so the correct behaviour is refusal.

### F2. CSV dataset
- 35 data rows, 9 columns, UTF-8.
- Status counts verified programmatically: **Closed 27, Open 5, In progress 3**.
- 8 records have no usable error code. The teacher README describes this as "eight tickets have an empty `error_code`"; the CSV literally contains **6 empty strings** (`T-2025-1011`, `T-2025-1017`, `T-2025-1020`, `T-2025-1026`, `T-2025-1031`, `T-2025-1034`) **plus 2 `N/A` values** (`T-2025-1008`, `T-2025-1009`) = 8 records without a real code. Implementation treats both forms as "not recorded" and documents this interpretation.
- The teacher README mentions three of these are physical damage or configuration, not faults. The CSV supports this reading: `T-2025-1008` cracked case, `T-2025-1020` cracked case, `T-2025-1034` extended-plan question. Other no-code tickets are symptoms that still need normal triage; an empty code is never by itself an error classification.
- All 35 serial numbers are unique in this dataset, so serial lookup returns one ticket. The code still supports a list of matches for future data.
- Regression cases confirmed:
  - `T-2025-1026`: `SH-X2-200`, `SHX2-25-029003`, symptom "Customer reports a burning smell", status `Open`, empty error code → immediate escalation.
  - `T-2025-1012`: `SH-X2-100`, `E-07`, "Dead LAN ports 3 and 4", resolution "Third repair of same fault; refund approved" → refund rule.
  - `T-2025-1031`: `SH-X2-200`, `SHX2-22-004129`, "Second repair of the WAN port on this serial", resolution "Goodwill refused: already granted once on this serial" → goodwill rule.

## G. Expected application behaviour

| Input | Expected route | Expected output |
|---|---|---|
| "What is the warranty period of the gateway?" | RAG | Grounded answer: 24 months from purchase; source `Warranty_and_Service_Policy__WAR-POL-211.pdf`, page 1 |
| "What does three short red blinks after a firmware update mean?" | RAG | Corrupted firmware image, recovery mode active; source `Product_Manual_SmartHub_X2__PRD-MAN-210.pdf`, page 5 |
| "What is the default Wi-Fi password?" | RAG → refuse | No answer; states the supplied documents do not contain enough evidence; shows closest passages labelled insufficient |
| "How many tickets are open and how many are in progress?" | CSV tool | Open 5, In progress 3, Closed 27, Total 35; tool trace shows `count_tickets_by_status` |
| "Show me ticket T-2025-1026" | CSV tool | Ticket fields plus immediate P1 escalation notice; tool trace shows `search_service_ticket` |
| "Check serial SHX2-23-005501" | CSV tool | T-2025-1012 with refund notice |
| "I smell burning from the gateway" | Safety escalation | Tell user to switch off and unplug, do not open the case, no ordinary troubleshooting; cite FAQ p.6 / policy p.6 |
| "I want to speak to a human about my refund" | Human handoff | Explain that a human must handle it, give documented contact channel; no fake refund action |

## H. Recommended architecture

The simplest architecture that supports A + B + D:

```text
Streamlit UI (app.py)
   |
   +-- Chat service (deterministic router + safety gate)
   |      +-- CSV routes  -> LangChain create_agent -> @tool functions -> data_service -> CSV
   |      +-- Document routes -> RAG -> Chroma -> grounded LLM answer
   |      +-- Safety/human routes -> deterministic, evidence-backed handoff
   |
   +-- Knowledge Base tab -> RAG directly (full evidence panel)
   +-- Tickets tab -> data_service directly (forms + statistics)

Supporting modules:
config.py, llm.py, embeddings.py, data_service.py, tools.py, agent.py,
ingest.py, rag.py, router.py, chat_service.py
```

Design decisions:
- **Use the agent for CSV tasks, RAG directly for document tasks.** This is a deliberate routing decision that guarantees citations and prevents the agent from paraphrasing away page numbers. It still satisfies the `create_agent` requirement because the agent is genuinely constructed and genuinely handles the CSV tool requests.
- **Safety is deterministic and highest priority.** A burning smell must never depend on a model's mood.
- **Citations are assembled from retrieved metadata**, not from model-generated filenames. The model selects evidence indices; the application maps indices to `source` and `page`.
- **Local hash embeddings fallback** keeps retrieval and tests working without an API key. OpenAI embeddings are used when configured. The fallback is documented honestly as lexical, not semantic.
- **Chroma is the only vector store.** No SQL database is introduced.
- **CSV remains the only ticket source.** No fabricated or cached ticket records.

## I. Dependencies and technologies

| Technology | Purpose | Why chosen |
|---|---|---|
| Python 3.11+ (tested 3.14.10) | Runtime | Available on the machine; modern type hints |
| `langchain` 1.x | `@tool`, `create_agent` | Explicit assignment requirement |
| `langchain-openai` | Chat model and optional embeddings | Standard OpenAI-compatible integration |
| `langchain-chroma` + `chromadb` | Vector store | Explicit assignment requirement |
| `pypdf` | PDF text extraction | Simple, reliable, preserves page boundaries manually |
| `streamlit` | UI | Explicit assignment requirement |
| `python-dotenv` | Local secret configuration | Keeps keys out of source |
| `pytest` | Automated tests | Standard, readable |
| `python-pptx` | Presentation generation | Produces a real .pptx programmatically |
| `playwright` (dev only) | Real UI screenshots | Captures the working app, not mockups |

No LangGraph workflow is authored (the `langgraph` package is only a
transitive dependency of `create_agent`), no SQL database, no vector database
server, no authentication layer.

## J. Potential technical limitations and risks

1. **LLM availability and cost.** Answer generation and the agent need a chat model. Without a key, the app still does ticket lookup/statistics and retrieval, but it cannot generate prose answers. The UI must say this clearly.
2. **Embedding quality without a key.** The local hash embedding is lexical. It retrieves by token overlap and may miss paraphrases. OpenAI embeddings are the recommended setting. Tests verify retrieval on the teacher's example questions with the actual provider used.
3. **Refusal is probabilistic with an LLM.** A strict prompt plus "sufficient" flag plus evidence-index validation reduces hallucination, but no LLM is mathematically guaranteed. This is documented, and the unsupported-password case is part of the regression tests.
4. **Python 3.14 is new.** Some transitive packages may lag. The environment was verified to have wheels for all direct dependencies. `requirements.txt` will pin minimum versions that were actually installed.
5. **Chroma persistence and embedding changes.** Changing the embedding model invalidates the index. A manifest records provider/model/page hashes and triggers a rebuild.
6. **No write-back.** "Escalation" and "human handoff" produce instructions and a record to copy into a real system; they do not open real tickets. The UI states this.
7. **PDF text layout.** Tables extract as loose lines, so chunking may split a table row. Citations remain page-accurate, and chunks overlap to reduce context loss. No OCR is needed because all pages have a text layer.
8. **No Module C.** LangGraph state is intentionally omitted. Multi-turn memory in the chat is a simple Streamlit message history, not a persistent workflow graph.
9. **Single-user local app.** No concurrency controls, authentication, or audit log.
10. **Academic scope.** The dataset and documents are simulated training data. The app must not be presented as a production support system.

## K. Scope summary

**In scope:** Module A, Module B, Module D, routing, data-quality handling, tests, English README, Indonesian BACA, PowerPoint, final report.

**Out of scope:** Module C, authentication, real ticket creation, payment/refund execution, OCR, cloud deployment, multi-user persistence, fine-tuning, external web search.
