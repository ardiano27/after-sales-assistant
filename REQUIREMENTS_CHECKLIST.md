# Requirements Checklist — After-Sales Support Assistant

**Legend for Status:** `Planned` = not yet implemented/tested · `Pass` = implemented and verified by the stated test · `Partial` = implemented with a documented limitation · `N/A` = intentionally out of scope.
**Rule applied:** a requirement was never marked `Pass` before its cited verification was actually run. All statuses below were finalised after the final `pytest -q` run and the screenshot capture described in `FINAL_REPORT.md`.

**Final verification run:** `66 passed, 18 warnings in 38.94s` (2 December 2026). Warnings are third-party deprecations from `langsmith` and `chromadb`.

| ID | Requirement | Source | Implementation | Verification | Status |
|---|---|---|---|---|---|
| **A. Module A — Tool Calling** | | | | | |
| A1 | At least two custom tools created with `@tool` | Task sheet §5; teacher README scenario | Three tools in `src/tools.py` | `tests/test_tools.py::test_tools_are_registered_and_described` | Pass |
| A2 | Tool 1 searches real tickets by ticket ID | Task sheet §5 | `search_service_ticket` → `src/data_service.py` | `tests/test_tools.py::test_search_by_ticket_id` | Pass |
| A3 | Tool 1 searches real tickets by serial number | Task sheet §5 | `search_service_ticket` | `tests/test_tools.py::test_search_by_serial` | Pass |
| A4 | Tool 1 handles missing/invalid identifiers with friendly errors | Task sheet §5 | Validation + not-found branch | `tests/test_tools.py::test_search_invalid_inputs_return_friendly_errors`, `::test_search_missing_ticket_does_not_invent` | Pass |
| A5 | Tool 2 counts tickets by status | Task sheet §5 | `count_tickets_by_status` | `tests/test_tools.py::test_count_all_and_per_status` | Pass |
| A6 | Tool 2 distinguishes Open / In progress / Closed | Task sheet §5; teacher README | Tool + canonical status map | `tests/test_tools.py::test_count_all_and_per_status` | Pass |
| A7 | Tool 2 handles invalid status filters | Task sheet §5 | Validation with allowed values | `tests/test_tools.py::test_count_invalid_status` | Pass |
| A8 | Tools access the actual CSV, no hardcoded records | Task sheet §5; strict rules §16 | `src/data_service.py` reads `service_tickets.csv` on each call | `tests/test_data_service.py`; `tests/test_tools.py::test_tool_data_matches_csv` | Pass |
| A9 | Agent constructed with `create_agent` | Task sheet §5 | `src/agent.py::build_agent` | `tests/test_agent.py::test_agent_is_built_with_create_agent` | Pass |
| A10 | A realistic request actually triggers a tool call | Task sheet §5 | `src/chat_service.py` routes CSV questions to the agent | `tests/test_agent.py::test_real_agent_graph_calls_a_real_tool` (scripted model, real CSV) · live OpenAI path blocked by expired key | Partial |
| A11 | Tool execution evidence (name, args, output) displayed | Task sheet §5, §8 | `app.py` trace panel; `AgentResult.tool_trace` | `tests/test_app.py::test_chat_executes_real_ticket_tool`; `screenshots/03_ticket_tool_trace.png`, `03b_tool_output.png` | Pass |
| **B. Module B — RAG** | | | | | |
| B1 | Load all three supplied PDFs | Task sheet §6; teacher README | `src/ingest.py::load_pdf_pages`, `discover_pdfs` | `tests/test_rag.py::test_all_three_pdfs_load` | Pass |
| B2 | Extract document contents page by page | Task sheet §6 | `load_pdf_pages` using `pypdf` | `tests/test_rag.py::test_all_three_pdfs_load` | Pass |
| B3 | Split into chunks | Task sheet §6 | `split_pages` (`RecursiveCharacterTextSplitter`) | `tests/test_rag.py::test_chunking_preserves_page_metadata` | Pass |
| B4 | Store chunks in Chroma | Task sheet §6 | `build_vector_store` using `langchain-chroma` | `tests/test_rag.py::test_chroma_index_builds_and_persists`; `scripts/build_index.py --offline` reports 35 vectors | Pass |
| B5 | Retrieve relevant chunks | Task sheet §6 | `src/ingest.py::retrieve` | `tests/test_rag.py::test_retrieval_finds_warranty_page`, `::test_retrieval_finds_blink_code_page` | Pass |
| B6 | Generate answer from retrieved evidence | Task sheet §6 | `src/rag.py::answer_question` | `tests/test_rag.py::test_grounded_answer_and_citations`, `::test_offline_extractive_answer` | Pass |
| B7 | Every answer shows filename and page | Task sheet §6 | `RagAnswer.sources` built from Chroma metadata | `tests/test_rag.py::test_grounded_answer_and_citations`, `::test_raganswer_citation_labels` | Pass |
| B8 | Preserve source filename metadata | Task sheet §6 | `metadata["source"]` = original PDF filename | `tests/test_rag.py::test_chunking_preserves_page_metadata` | Pass |
| B9 | Preserve page number metadata through chunking | Task sheet §6 | `metadata["page"]`; splitter copies metadata | `tests/test_rag.py::test_chunking_preserves_page_metadata` | Pass |
| B10 | Refuse when evidence is insufficient | Task sheet §6; teacher README example 4 | `src/rag.py` sufficiency flag + threshold + strict prompt | `tests/test_rag.py::test_refuses_question_with_no_evidence`, `::test_model_refusal_is_honoured` | Pass |
| B11 | Refuse the "default Wi-Fi password" question | Teacher README example 4 | RAG grounding + regression test | `tests/test_rag.py::test_refuses_default_wifi_password`; `tests/test_app.py::test_chat_refusal_is_labelled_as_refusal` | Pass |
| B12 | Display retrieved sources in the UI | Task sheet §6, §8 | `app.py` source expanders and evidence table | `tests/test_app.py::test_knowledge_base_answer_has_citation`; `screenshots/02_warranty_sources.png`, `06_knowledge_base.png` | Pass |
| B13 | Index rebuild does not alter PDFs | Task sheet §6; strict rules | Rebuild deletes only `data/chroma` | SHA-256 checksums in `FINAL_REPORT.md` §11 | Pass |
| **C. Routing** | | | | | |
| C1 | Distinguish document / CSV / insufficient / human cases | Task sheet §6 | `src/router.py::classify` + `src/chat_service.py` | `tests/test_router.py` (8 tests) | Pass |
| C2 | CSV questions go to the tool agent | Task sheet §6 | `chat_service.answer_chat` | `tests/test_chat_service.py::test_ticket_stats_use_agent_when_available`, `::test_agent_failure_falls_back_to_direct_tool` | Pass |
| C3 | Document questions go to RAG | Task sheet §6 | `chat_service.answer_chat` | `tests/test_chat_service.py::test_document_question_uses_rag` | Pass |
| C4 | Safety cases escalate before any troubleshooting | Task sheet §6; FAQ-TS-212 p.6; teacher README | `router.is_safety_escalation` + `chat_service` | `tests/test_router.py::test_safety_priority`, `tests/test_chat_service.py::test_burning_smell_escalates`, `::test_safety_beats_ticket_and_refund` | Pass |
| C5 | Human-only requests hand off instead of pretending | Task sheet §6; WAR-POL-211 p.6 | `chat_service` human handoff | `tests/test_chat_service.py::test_human_handoff` | Pass |
| **D. Data processing** | | | | | |
| D1 | Use `service_tickets.csv` as the only ticket source | Task sheet §7 | `src/data_service.py` | `tests/test_data_service.py::test_load_35_tickets` | Pass |
| D2 | 35 records loaded | Teacher README; task sheet §7 | `load_tickets` | `tests/test_data_service.py::test_load_35_tickets` | Pass |
| D3 | 5 Open, 3 In progress, 27 Closed | Teacher README; task sheet §7 | `count_by_status` | `tests/test_data_service.py::test_status_counts_match_readme` | Pass |
| D4 | 8 records without a usable error code | Teacher README; task sheet §7 | `has_error_code`, `normalise_error_code` | `tests/test_data_service.py::test_missing_error_codes` | Pass |
| D5 | Empty error code is not treated as an error/fault | Teacher README; task sheet §7 | Summary note "not recorded; not necessarily a fault" | `tests/test_data_service.py::test_empty_code_is_not_a_fault` | Pass |
| D6 | T-2025-1026 burning smell open → immediate escalation | Teacher README; task sheet §7; FAQ p.6 | `ticket_flags` + safety route + tool notice | `tests/test_data_service.py::test_burning_smell_ticket_is_escalated`, `tests/test_tools.py::test_search_safety_ticket_shows_escalation` | Pass |
| D7 | T-2025-1012 third repair → refund rule | Teacher README; task sheet §7 | `ticket_flags` refund detection | `tests/test_data_service.py::test_refund_case` | Pass |
| D8 | T-2025-1031 second goodwill → refused | Teacher README; task sheet §7 | `ticket_flags` goodwill detection | `tests/test_data_service.py::test_goodwill_case` | Pass |
| D9 | Original CSV not modified | Strict rules §16 | Read-only access; no write calls | SHA-256 `6B1B1664…902D3A` unchanged (`FINAL_REPORT.md` §11) | Pass |
| D10 | Invalid inputs handled without crashes | Task sheet §7 | Validation and exceptions | `tests/test_data_service.py::test_invalid_inputs` | Pass |
| **E. Interface — Module D** | | | | | |
| E1 | Streamlit app starts without error | Task sheet §8 | `app.py` | `tests/test_app.py::test_app_starts_without_exception` | Pass |
| E2 | Chat executes real routing/agent/RAG | Task sheet §8 | `app.py` chat tab | `tests/test_app.py::test_chat_executes_real_ticket_tool`, `::test_chat_safety_escalation_is_visible` | Pass |
| E3 | Knowledge-base Q&A view | Task sheet §8 | `app.py` KB tab | `tests/test_app.py::test_knowledge_base_answer_has_citation`; `screenshots/06_knowledge_base.png` | Pass |
| E4 | Ticket lookup view | Task sheet §8 | `app.py` tickets tab | `tests/test_app.py::test_ticket_lookup_shows_safety_flag`; `screenshots/05_ticket_lookup.png` | Pass |
| E5 | Ticket statistics view | Task sheet §8 | `app.py` tickets tab | `tests/test_app.py::test_ticket_metrics_match_dataset` | Pass |
| E6 | Source display with filename/page/score | Task sheet §8 | `app.py` source table | `screenshots/02_warranty_sources.png` | Pass |
| E7 | Tool trace display | Task sheet §8 | `app.py` trace expander | `screenshots/03_ticket_tool_trace.png`, `03b_tool_output.png` | Pass |
| E8 | Error/refusal/escalation notifications | Task sheet §8 | `st.error`, `st.warning`, `st.info` states | `tests/test_app.py::test_chat_safety_escalation_is_visible`, `::test_chat_refusal_is_labelled_as_refusal` | Pass |
| E9 | Configuration status visible | NFR-5 | Sidebar status | `screenshots/01_home.png` (sidebar shows provider, index, LLM status) | Pass |
| **F. Documentation and deliverables** | | | | | |
| F1 | English README with all required sections | Task sheet §11 | `README.md` | Manual review (14 sections) | Pass |
| F2 | README setup/requirements.txt accurate | Task sheet §11 | `requirements.txt` | Packages installed from it in `.venv`; full suite run | Pass |
| F3 | API key configuration documented | Task sheet §11 | `.env.example` + README §3/§11 | Manual review | Pass |
| F4 | Modules implemented listed | Task sheet §11 | README §2 and `app.py` About tab | Manual review | Pass |
| F5 | ≥2 reproducible input → output examples | Task sheet §11 | README §4 (6 examples); `FINAL_REPORT.md` §6 (4 exact outputs) | Re-ran all four teacher examples offline on 2 Dec 2026 | Pass |
| F6 | Indonesian BACA.md with required topics | Task sheet §12 | `BACA.md` | Manual review against code | Pass |
| F7 | ≥15 lecturer-style Q&A in BACA.md | Task sheet §12 | `BACA.md` §6 | Counted: 18 Q&A | Pass |
| F8 | Five-minute English PowerPoint | Task sheet §13 | `After_Sales_Support_Assistant.pptx` | 10 slides; exported to PNG and visually inspected | Pass |
| F9 | Real screenshots, no fabrications | Task sheet §13 | Playwright capture of the running app | 8 PNG files inspected; script `scripts/capture_screenshots.py` | Pass |
| F10 | Speaker notes / explanation guide | Task sheet §13 | PPT notes on all 10 slides + `PRESENTATION_GUIDE.md` | Notes count verified = 10 | Pass |
| F11 | `.env.example` placeholders only | Task sheet §9; strict rules | `.env.example` | Key-pattern scan found no secret; `.env` untracked | Pass |
| F12 | `FINAL_REPORT.md` with actual results | Task sheet §14 | `FINAL_REPORT.md` | Contains the real 66-test run, build output and checksums | Pass |
| F13 | Three official deliverables complete | Task sheet §15 | source, `README.md`, `After_Sales_Support_Assistant.pptx` | Final directory verification | Pass |
| **G. Non-functional** | | | | | |
| G1 | Key never committed | NFR-5 | `.gitignore`, `.env.example` | `git status` shows only `.env.example`; no `sk-…` pattern in project files | Pass |
| G2 | Original teacher files preserved | Strict rules §16 | `TEACHER_README.md` copy; PDFs/CSV untouched | SHA-256 checksums; `TEACHER_README.md` matches `git show HEAD:README.md` exactly | Pass |
| G3 | No fabricated tickets or answers | Strict rules §16 | CSV-backed tools; grounded RAG | Tests + code review + screenshot inspection | Pass |
| G4 | Tests actually executed | Task sheet §7, §14 | `pytest -q` | `66 passed, 18 warnings in 38.94s` | Pass |
| G5 | Module C not implemented | Task sheet §3 | No LangGraph graph, node, state or checkpointer authored | Dependency audit: `langgraph` exists only as a transitive dependency of `langchain==1.5.2`; no project import | Pass |
| G6 | Understandable modular code | Task sheet §9 | `src/` modules with docstrings/type hints | Code review; module table in README §2 | Pass |

---

## Traceability notes

- **Teacher README example 1** ("warranty period") → B5, B6, B7, F5.
- **Teacher README example 2** ("three short red blinks") → B5, B6, B7, F5.
- **Teacher README example 3** ("how many open / in progress") → A5, A6, D3, F5.
- **Teacher README example 4** ("default Wi-Fi password") → B10, B11.
- **Teacher README data-quality bullets** → D3–D8.
- **Task sheet Module C** → deliberately excluded; the installed `langgraph`
  package is only a transitive dependency of `create_agent`.

## Conflict log

| Conflict | Resolution |
|---|---|
| "Update README.md" vs "never delete teacher files" | Teacher file copied verbatim to `TEACHER_README.md`; new `README.md` written as the official deliverable |
| Teacher README says 8 "empty" error codes; CSV has 6 empty + 2 `N/A` | Treat both as "no usable error code"; documented in analysis and tests |
| Task sheet calls `create_agent` central, but citations must be exact | Agent handles tool/CSV routes; RAG handles document routes directly; citations are assembled from metadata, not model text |
| `langgraph` installed but Module C is not implemented | It is a transitive dependency of LangChain 1.x's `create_agent`; no graph/state is authored, and this row records that accurately |
| Module C optional | Not implemented; documented as an intentional scope decision |
| Expired OpenAI key blocks live demo | Offline extractive mode is labelled in-app; real agent graph tested with a scripted model; limitation repeated in README, BACA, report and deck |
