# Final Report — After-Sales Support Assistant (SmartHub X2)

**Project:** Python Agent Application — Final Project
**Application:** After-Sales Support Assistant for the SmartHub X2 gateway
**Report date:** 2 December 2026
**Environment:** Windows 11, Python 3.14.10, project-local `.venv`

---

## 1. Executive summary

This project delivers a runnable after-sales support assistant with three
working capabilities:

- **Module A — tool calling:** an agent built with LangChain `create_agent`
  and three custom `@tool` functions that read the real
  `service_tickets.csv`. Tool name, arguments and raw output are captured and
  displayed in the UI.
- **Module B — RAG:** the three supplied PDFs are loaded page by page, chunked,
  embedded into a persistent Chroma collection, retrieved, and answered with
  citations built from document metadata. When the evidence is insufficient,
  the assistant refuses to answer.
- **Module D — Streamlit interface:** a four-tab application that runs the real
  routing, agent, tools and RAG logic, and shows sources, tool traces, refusals
  and safety warnings.

**Module C (LangGraph) was intentionally not implemented**, which the task
sheet permits. No LangGraph graph, node, state or checkpointer is authored in
this project. The `langgraph` package is installed only as a transitive
dependency of LangChain 1.x, whose `create_agent` uses it internally; that is
framework plumbing, not a Module C implementation.

The project was verified with **66 automated tests, all passing**
(`66 passed, 18 warnings in 38.94s`), plus real browser screenshots of the
running application and a 10-slide presentation with speaker notes.

> **Update after the first report.** The interface was restyled as a custom
> pixel service-bench console (`src/ui_theme.py`), and the chat provider now
> prefers **OpenRouter's free tier** (`OPENROUTER_API_KEY`) with native OpenAI as
> a fallback. The screenshots were recaptured and the suite still reports
> `66 passed`. The historical results below were produced before the restyle;
> free-tier live calls require the user's own key.

One environment limitation is reported honestly: the `OPENAI_API_KEY` available
during development was **expired** (HTTP 401). Live OpenAI calls could not be
demonstrated. The application therefore runs in a clearly labelled **offline
extractive mode** for document answers, and a clearly labelled **direct-tool**
mode for ticket answers when no LLM is available. The real LLM code paths and
the real `create_agent` graph are still exercised by tests using a scripted
LangChain chat model. No API success, ticket, page number or test result in this
report is fabricated.

---

## 2. Deliverables

| Deliverable | Path | Status |
|---|---|---|
| Runnable source code | `app.py`, `src/`, `scripts/` | Complete, tested |
| English README | `README.md` | Complete |
| PowerPoint (5 minutes) | `After_Sales_Support_Assistant.pptx` | 10 slides, speaker notes on all 10 |
| Indonesian walkthrough | `BACA.md` | 18 lecturer-style Q&A |
| Presentation guide | `PRESENTATION_GUIDE.md` | Slide script, timing, demo plan, Q&A |
| Final report | `FINAL_REPORT.md` | This document |
| Project analysis | `PROJECT_ANALYSIS.md` | Requirements interpretation and decisions |
| Requirements checklist | `REQUIREMENTS_CHECKLIST.md` | 67 requirements traced to implementation and tests |
| Screenshots | `screenshots/01_home.png` … `06_knowledge_base.png` | Captured from the running app |
| Teacher README (preserved) | `TEACHER_README.md` | Byte-identical to the original |

---

## 3. Environment and dependencies

| Item | Value |
|---|---|
| OS | Windows (win32) |
| Python | 3.14.10 |
| Virtual environment | `.venv` (project-local) |
| Streamlit | 1.68.0 |
| LangChain | 1.5.2 |
| langchain-openai | 1.8.5 |
| langchain-chroma | 1.2.0 |
| chromadb | 1.5.9 |
| langchain-text-splitters | 1.2.0 |
| pypdf | 7.2.0 |
| python-pptx | 1.0.2 |
| pandas | 3.1.2 |
| pytest | 9.2.0 |
| Playwright (screenshots only) | 1.65.3 |

Dependencies are pinned in `requirements.txt`. `python-dotenv`, `openai` and
`pandas` are supporting libraries.

---

## 4. Data verification

`service_tickets.csv` was read directly and verified programmatically.

| Fact | Expected | Actual | Verified by |
|---|---:|---:|---|
| Total tickets | 35 | 35 | `test_load_35_tickets` |
| Open | 5 | 5 | `test_status_counts_match_readme` |
| In progress | 3 | 3 | `test_status_counts_match_readme` |
| Closed | 27 | 27 | `test_status_counts_match_readme` |
| Active (Open + In progress) | 8 | 8 | `test_status_counts_match_readme` |
| No usable error code | 8 | 8 (6 empty + 2 `N/A`) | `test_missing_error_codes` |
| T-2025-1026 burning smell, Open → P1 | yes | yes | `test_burning_smell_ticket_is_escalated` |
| T-2025-1012 third repair → refund rule | yes | yes | `test_refund_case` |
| T-2025-1031 second goodwill → refused | yes | yes | `test_goodwill_case` |

The CSV was never modified. Empty and `N/A` error codes are both treated as
“not recorded”, and are never rendered as a fault code.

---

## 5. RAG verification

Index build result (`python scripts/build_index.py --offline`):

```text
Chroma index ready
  directory          : ...\data\chroma
  manifest           : ...\data\index_manifest.json
  documents          : 3
  pages              : 18
  chunks in manifest : 35
  vectors in Chroma  : 35
  embedding          : local:minilm-l6-v2
  embedding provider : local
  stale              : False
```

Verified behaviour:

- all three PDFs load, six pages each (`test_all_three_pdfs_load`);
- chunk metadata keeps `source`, `page`, `doc_code`, `chunk_index`
  (`test_chunking_preserves_page_metadata`);
- the Chroma collection persists to disk (`test_chroma_index_builds_and_persists`);
- retrieval finds the warranty page (`test_retrieval_finds_warranty_page`);
- retrieval finds the blink-code page (`test_retrieval_finds_blink_code_page`);
- citations are assembled from metadata, not model text
  (`test_citations_come_from_metadata_not_model_text`);
- an answer that cites no valid evidence is rejected
  (`test_answer_without_valid_citation_is_rejected`);
- the insufficient-evidence question is refused
  (`test_refuses_default_wifi_password`, `test_refuses_question_with_no_evidence`).

---

## 6. Actual reproducible examples

All four were executed in this build with:

```powershell
$env:EMBEDDING_PROVIDER = "local"
$env:OPENAI_API_KEY = ""
```

### Example 1 — warranty (teacher example 1)

**Input:** `What is the warranty period of the gateway?`

**Output:**

```text
The supplied documents state:

- SmartHub gateway 24 months Date of purchase
- Standard 0 24 months gateway, 12

**Sources**
- `Warranty_and_Service_Policy__WAR-POL-211.pdf` - page 1
- `Warranty_and_Service_Policy__WAR-POL-211.pdf` - page 4
```

Route: `knowledge_base` · mode: `extractive` · refused: `False`.
The authoritative statement is page 1; page 4 is a plan comparison table.

### Example 2 — blink code (teacher example 2)

**Input:** `What does three short red blinks after a firmware update mean?`

**Output:**

```text
The supplied documents state:

- Three short red blinks, pause, repeated: firmware image corrupted, recovery mode active.
- Five short red blinks: the update file signature is invalid; the previous firmware is kept.

**Sources**
- `Product_Manual_SmartHub_X2__PRD-MAN-210.pdf` - page 5
```

Route: `knowledge_base` · mode: `extractive`.

### Example 3 — ticket statistics (teacher example 3)

**Input:** `How many tickets are open and how many are in progress?`

**Output (raw tool result shown in the UI):**

```text
Ticket statistics for status filter: all
Source: service_tickets.csv (read-only teacher dataset)
Total tickets: 35
Open: 5
In progress: 3
Closed: 27
Active (Open + In progress): 8
Ticket IDs: T-2025-1001, ... (truncated after 12)
```

Route: `ticket_stats` · mode: `direct-tool` · refused: `False`.
Tool trace: `count_tickets_by_status({"status": "all"})`.

### Example 4 — insufficient evidence (teacher example 4)

**Input:** `What is the default Wi-Fi password?`

**Output:**

```text
I cannot answer this from the supplied documents. The knowledge base does not
contain enough evidence to answer the question, so I will not guess. Please
rephrase the question, or escalate to a human support agent if you need an
authoritative answer.
```

Route: `knowledge_base` · mode: `extractive` · refused: `True`.
The UI labels the nearest retrieved passages as **“Closest evidence
considered — not used to answer”**, so a refusal never looks like a
citation-backed answer.

---

## 7. Test results

Command:

```powershell
pytest -q
```

Actual result of the final run:

```text
66 passed, 18 warnings in 38.94s
```

The 18 warnings are third-party `DeprecationWarning`s from `langsmith` and
`chromadb` about `asyncio.iscoroutinefunction`, not application failures.

| Test file | Tests | Scope |
|---|---:|---|
| `test_data_service.py` | 10 | CSV loading, counts, missing codes, flags, invalid input |
| `test_tools.py` | 11 | tool registration, lookup, validation, counts, citations, refusal |
| `test_agent.py` | 5 | `create_agent`, trace pairing, real agent graph with a real tool |
| `test_rag.py` | 14 | PDF loading, metadata, Chroma, retrieval, citations, refusal |
| `test_router.py` | 8 | routing priority, identifier and status extraction |
| `test_chat_service.py` | 11 | safety, handoff, agent path, direct-tool fallback, RAG, errors |
| `test_app.py` | 7 | Streamlit startup, metrics, chat, safety, lookup, citation, refusal |
| **Total** | **66** | |

Notable tests:

- `test_real_agent_graph_calls_a_real_tool` builds the real `create_agent`
  graph with a scripted chat model, lets it choose `count_tickets_by_status`,
  and asserts the tool read the real CSV. This validates the agent/tool loop
  without a live API.
- `test_agent_failure_falls_back_to_direct_tool` proves that when the model
  cannot be reached the application executes the real tool and labels the result
  `direct-tool` instead of pretending the agent reasoned.
- `test_safety_beats_ticket_and_refund` proves safety routing wins even when the
  message also contains a ticket ID and a refund request.
- `test_chat_refusal_is_labelled_as_refusal` proves the UI surfaces a refusal as
  an error and stores `refused=True`.

---

## 8. Interface verification

The app was started (headless, port 8502, offline mode) and driven with
Playwright using the installed Chrome browser. Screenshots were captured from
the real rendered application, not mocked:

| Screenshot | What it shows |
|---|---|
| `screenshots/01_home.png` | Home state, tabs, examples, sidebar configuration |
| `screenshots/02_warranty_sources.png` | Warranty answer with `WAR-POL-211` pages 1 and 4 |
| `screenshots/03_ticket_tool_trace.png` | Opened tool-trace panel |
| `screenshots/03b_tool_output.png` | Raw `count_tickets_by_status` output (35 / 5 / 3 / 27) |
| `screenshots/04_safety_escalation.png` | Burning-smell P1 escalation warning |
| `screenshots/05_ticket_lookup.png` | Tickets tab result for T-2025-1026 |
| `screenshots/05b_ticket_safety_flag.png` | Deterministic `SAFETY ESCALATION` notice |
| `screenshots/06_knowledge_base.png` | Knowledge-base tab answer with citation |

The presentation deck embeds `02_warranty_sources.png`, `03b_tool_output.png`
and `05b_ticket_safety_flag.png`.

---

## 9. Presentation

`After_Sales_Support_Assistant.pptx`

- 10 slides, 16:9 (13.333 × 7.5 in)
- speaker notes on all 10 slides
- timing plan ≈ 5 minutes (see `PRESENTATION_GUIDE.md`)
- every number in the deck matches this report: 66 tests, 35 tickets,
  5/3/27, 18 pages, 35 chunks

Slide order: title → four required behaviours → architecture → Module A →
Module B → safety and routing → interface screenshot → evidence screenshots →
results and limitations → conclusion.

The deck was rendered to PNG through PowerPoint to check layout; all slides were
visually inspected for overflow and overlap.

---

## 10. Limitations and blocked items

These are reported rather than hidden.

1. **Live chat key.** The current default is a free OpenRouter model; live calls
   require the user's own `OPENROUTER_API_KEY`, and free models are rate-limited.
   The historical development `OPENAI_API_KEY` was expired
   (`401 - Your API key has expired`), so live OpenAI calls could not be
   demonstrated. Consequences:
   - without a usable key, document answers use the labelled `extractive` mode;
   - ticket answers use the labelled `direct-tool` mode;
   - the real agent graph and LLM code paths are still tested with a scripted
     LangChain model.
2. **Offline embedding model.** Chroma's ONNX `all-MiniLM-L6-v2` (~80 MB) is
   downloaded on first use. If that download fails, the app falls back to a
   lexical hash embedding and reports it; retrieval quality would drop, and the
   UI shows the active provider.
3. **Extractive answers are terse.** They quote real sentences and can read like
   fragments (for example “Standard 0 24 months gateway, 12”), because they are
   verbatim document text rather than fluent generation. They are explicitly
   labelled as non-LLM.
4. **Simulated data.** The PDFs and tickets are training data. The application
   is not approved for production decisions, real refunds or real safety
   incidents.
5. **Module C not implemented.** Intentional scope decision permitted by the
   task sheet.
6. **No authentication.** The Streamlit app is a local demonstration; it has no
   user accounts, access control or rate limiting.

---

## 11. Integrity checks

### Teacher files

SHA-256 of the teacher-provided inputs, computed after all work:

```text
service_tickets.csv                                  6B1B166477930B204AAA9EA9E5528AD0F4FD23D6915285EE3E04473F7D902D3A
Product_Manual_SmartHub_X2__PRD-MAN-210.pdf          DC8C368A3128ACDE9A37270273A6BF0CAF71D50ED8C6A73E3143FD9B1847B458
Warranty_and_Service_Policy__WAR-POL-211.pdf         C7DB1184883948F6DDD66D35105FF3CB783544BCB1E0D009E80462FD39143DEF
Troubleshooting_Guide_and_FAQ__FAQ-TS-212.pdf        EFC76A9C8C5E43FC5A903E7639B2EFBB5BB2420F30CB4D2DBE190D89D0575579
TEACHER_README.md                                    FA9053FBA4528F2A5855F149227D1EC0623B35D2D70772DA1FEB187ABC619B61
```

`TEACHER_README.md` was compared to the original `README.md` from git
(`git show HEAD:README.md`): identical SHA-256 and zero differing lines.

The Chroma rebuild writes only inside `data/chroma` and
`data/index_manifest.json`. No PDF or CSV file is written by the application.

### Secrets

- `.env` is git-ignored and is not part of the deliverables.
- `.env.example` contains placeholders only.
- No API key appears in source, tests, documentation, screenshots or the deck.

---

## 12. How to reproduce from scratch

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt

Copy-Item .env.example .env
# Optional: put a free OPENROUTER_API_KEY in .env for live LLM mode.
# Native OpenAI remains supported as a fallback.

# Offline demo, no key required:
$env:EMBEDDING_PROVIDER = "local"
python scripts/build_index.py --offline
streamlit run app.py

# Verification:
pytest -q
```

Expected: the index reports 3 documents, 18 pages, 35 chunks, `stale: False`,
and the tests report `66 passed`.

To regenerate the visual deliverables (only needed after UI changes):

```powershell
# with the app already running on port 8502
python scripts/capture_screenshots.py
python scripts/make_presentation.py
```

---

## 13. Requirement traceability

All 67 checklist items in `REQUIREMENTS_CHECKLIST.md` are traced to a file and,
where applicable, to a named test, screenshot or command. Items marked
`Partial` are limited only by the expired API key; each one states the offline
verification used instead.

Module coverage:

| Module | Required | Implemented | Evidence |
|---|---|---|---|
| A — Tool calling | yes | yes | 3 `@tool`s, `create_agent`, trace in UI, 16 tests |
| B — RAG | yes | yes | 3 PDFs → 18 pages → 35 chunks, citations, refusal, 14 tests |
| C — LangGraph | optional | no | intentional; no graph/state authored (transitive dependency only) |
| D — Streamlit | yes | yes | 4 tabs, real logic, 7 AppTest tests, 8 screenshots |

---

## 14. Conclusion

The application meets the selected modules with real data access, real
retrieval, real tool execution and real UI behaviour. Its most important
properties are not the happy path but the guardrails: citations come from
metadata, insufficient evidence is refused, safety incidents are escalated
before troubleshooting, and human-only actions are handed off honestly. The one
environment limitation — an expired API key — is labelled in the application and
documented in every deliverable instead of being concealed.
