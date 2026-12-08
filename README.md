# After-Sales Support Assistant — SmartHub X2

A working Python agent application for a consumer-electronics after-sales desk.
It answers questions from three supplied PDF handbooks, looks up real service
tickets in a CSV file with tool calls, refuses when the documents do not contain
the answer, escalates safety incidents immediately, and hands human-only actions
to a person.

The interface is a Streamlit chat application (Module D). The project implements
**Module A (tool calling)** and **Module B (RAG)**. **Module C (LangGraph) is
intentionally not implemented**, as allowed by the task sheet: no LangGraph
graph, node, state or checkpointer is authored here. LangGraph is present only
as a transitive dependency of LangChain 1.x, because `create_agent` is built on
it internally; that framework detail is not a Module C implementation.

> All PDFs and ticket rows are **simulated training data** supplied with the
> assignment. The application never invents a ticket, a page number or a policy.

---

## 1. What it does

| User asks | Route | What happens |
|---|---|---|
| “What is the warranty period of the gateway?” | Knowledge base (RAG) | Retrieves Chroma chunks, answers only from evidence, adds `filename — page` citations |
| “What does three short red blinks mean?” | Knowledge base (RAG) | Same pipeline; cites PRD-MAN-210 page 5 |
| “How many tickets are open and in progress?” | Ticket statistics (agent/tool) | Calls `count_tickets_by_status` over `service_tickets.csv` |
| “What is the status of T-2025-1026?” | Ticket lookup (agent/tool) | Calls `search_service_ticket`, shows the row and deterministic safety/refund/goodwill notices |
| “What is the default Wi-Fi password?” | Knowledge base (RAG) | Refuses: the documents do not contain the answer |
| “There is a burning smell” | Safety escalation | Stops troubleshooting, says switch off/unplug, opens a P1 case |
| “I want a refund” | Human handoff | Explains that a human must approve it; shows the real support channels |

Every answer in the UI also shows:

- the route and execution mode;
- a **Sources** panel with the exact PDF filename, page, document code,
  relevance score and a real excerpt;
- a **Tool execution trace** with the tool name, arguments and raw output;
- explicit warning/error states for refusals, safety cases and failures.

---

## 2. Architecture

```mermaid
flowchart TD
    Q[User question] --> R{Deterministic router}
    R -->|smoke / burning / liquid| S[Safety escalation<br/>policy + real page excerpt]
    R -->|refund / complaint / account| H[Human handoff<br/>policy + real page excerpt]
    R -->|ticket ID or serial| A[create_agent<br/>+ CSV tools]
    R -->|count / status stats| A
    R -->|document question| G[RAG pipeline]
    A --> T1[search_service_ticket]
    A --> T2[count_tickets_by_status]
    A --> T3[search_knowledge_base]
    T1 --> CSV[(service_tickets.csv)]
    T2 --> CSV
    G --> V[(Chroma index)]
    T3 --> V
    V --> P[3 supplied PDFs]
    S --> UI[Streamlit UI]
    H --> UI
    A --> UI
    G --> UI
    UI --> X[Sources + tool trace + status]
```

**Why document questions bypass the agent.** The agent is used for ticket/CSV
work. Document questions go directly to the RAG module so the citation block is
always built from Chroma metadata and cannot be paraphrased or hallucinated by
the model. The knowledge-base tool is still registered on the agent for mixed
questions.

### Modules

| Module | File(s) | Responsibility |
|---|---|---|
| Configuration | `src/config.py` | Paths, status aliases, safety/human patterns, thresholds |
| Data access | `src/data_service.py` | Read-only CSV loading, validation, counts, flags |
| Tools | `src/tools.py` | Three custom `@tool` functions |
| Agent | `src/agent.py` | `create_agent`, tool-trace capture, fake-model injection |
| Embeddings | `src/embeddings.py` | OpenAI embeddings or offline ONNX MiniLM fallback |
| Ingestion | `src/ingest.py` | pypdf extraction, chunking, Chroma build/retrieve, manifest |
| RAG | `src/rag.py` | Grounded answer, metadata citations, refusal, offline extractive mode |
| Routing | `src/router.py` | Deterministic safety/human/ticket/document classification |
| Orchestration | `src/chat_service.py` | One chat turn with honest fallbacks |
| UI | `app.py` | Streamlit chat, knowledge-base, tickets and about tabs |
| Tests | `tests/` | 66 automated tests (data, tools, agent, RAG, router, UI) |

---

## 3. Quick start

Tested on Windows with Python 3.14.10. Linux/macOS commands are equivalent.

```powershell
# 1. Create and activate a virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2. Install dependencies
python -m pip install --upgrade pip
pip install -r requirements.txt

# 3. Configure the application (a free OpenRouter key is recommended)
Copy-Item .env.example .env
#    Edit .env and add OPENROUTER_API_KEY (free). Native OpenAI is optional.

# 4. Build the Chroma index (offline mode needs no API key)
python scripts/build_index.py --offline

# 5. Run the application
streamlit run app.py
```

Open <http://localhost:8501>.

### Fully offline demo

The application works without an API key:

```powershell
$env:EMBEDDING_PROVIDER = "local"
python scripts/build_index.py --offline
streamlit run app.py
```

- Embeddings: Chroma's ONNX **all-MiniLM-L6-v2** model, downloaded once
  (~80 MB) and cached by Chroma.
- Answers: a **clearly labelled extractive mode** quotes the most relevant
  document sentences and cites their pages. It is not presented as an LLM answer.
- Ticket routes: the tool executes directly and the UI labels the result
  `direct-tool` instead of pretending the agent reasoned about it.

### Live LLM mode

The recommended chat provider is **OpenRouter's free tier**. Create a key at
<https://openrouter.ai/keys> (no card required), then put it in `.env`:

```dotenv
OPENROUTER_API_KEY=sk-or-v1-...
OPENROUTER_MODEL=nvidia/nemotron-3.5-super-vl:free
OPENROUTER_FALLBACK_MODELS=particle-ai/particle-1:free,liquid/lfm-3-1.7b:free
OPENROUTER_BASE_URL=https://openrouter.ai/api/v1
EMBEDDING_PROVIDER=local
```

OpenRouter is OpenAI-compatible, so the application reuses the same
`ChatOpenAI` code path. The default model is free, supports tool calling and
structured output, and has a 1M-token context. If it is rate-limited, the two
free fallbacks are tried automatically. Free models share a global rate limit
(20 requests/minute, and 50 requests/day until the account has purchased 10
credits).

OpenRouter does **not** serve this project's embedding model, so the Chroma
index stays local (`EMBEDDING_PROVIDER=local`). That needs no second API key.

Native OpenAI is still supported as a fallback. With no OpenRouter key, set:

```dotenv
OPENAI_API_KEY=sk-...
OPENAI_MODEL=gpt-4o-mini
EMBEDDING_PROVIDER=auto
```

Then rebuild the index once with `python scripts/build_index.py --force` and
restart Streamlit. Document answers use strict structured output; citations are
still assembled from Chroma metadata.

> **Honest limit.** Live OpenRouter calls require your own key; the repository
> ships without one. Every code path is covered by tests. The original
> development environment's OpenAI key was expired (`401 - Your API key has
> expired`), so the historical example outputs below were produced in offline
> mode and are labelled as such. No test result or API response is fabricated.

---

## 4. Reproducible input → output examples

These are **actual outputs** from this build with
`EMBEDDING_PROVIDER=local` and no API key.

### Example 1 — document question (teacher example 1)

**Input**

```text
What is the warranty period of the gateway?
```

**Output**

```text
The supplied documents state:

- SmartHub gateway 24 months Date of purchase
- Standard 0 24 months gateway, 12

**Sources**
- `Warranty_and_Service_Policy__WAR-POL-211.pdf` - page 1
- `Warranty_and_Service_Policy__WAR-POL-211.pdf` - page 4
```

Mode: `extractive`. The authoritative answer is on **WAR-POL-211 page 1**;
page 4 is an additional plan-comparison table.

### Example 2 — ticket statistics (teacher example 3)

**Input**

```text
How many tickets are open and how many are in progress?
```

**Output (abridged)**

```text
Ticket statistics for status filter: all
Source: service_tickets.csv (read-only teacher dataset)
Total tickets: 35
Open: 5
In progress: 3
Closed: 27
Active (Open + In progress): 8
```

Tool trace:

```text
count_tickets_by_status({"status": "all"})
```

### Example 3 — insufficient evidence (teacher example 4)

**Input**

```text
What is the default Wi-Fi password?
```

**Output**

```text
I cannot answer this from the supplied documents. The knowledge base does not
contain enough evidence to answer the question, so I will not guess. Please
rephrase the question, or escalate to a human support agent if you need an
authoritative answer.
```

Mode: `extractive`, `refused=True`. No answer is invented.

### Example 4 — safety escalation

**Input**

```text
My gateway smells like burning plastic, what should I do?
```

**Output (abridged)**

```text
### Safety escalation - stop normal troubleshooting

Please switch the SmartHub X2 off and unplug it from the wall socket, and do not
open the case. Because the report involves smoke, a burning smell or liquid,
this is a P1 safety case and needs immediate human escalation - not ordinary
Wi-Fi, firmware or reset troubleshooting.
```

Sources: `Troubleshooting_Guide_and_FAQ__FAQ-TS-212.pdf` page 6.

### Example 5 — safety beats refund and ticket routing

**Input**

```text
Ticket T-2025-1026 has a burning smell. I want a refund now.
```

The router returns **safety escalation**, not human handoff and not ticket
lookup. The answer also appends the real ticket status and the deterministic
`SAFETY ESCALATION` notice from the CSV row.

### Example 6 — ticket lookup with a policy flag

**Input**

```text
What is the status of T-2025-1012?
```

The tool returns the real row and a `REFUND RULE` notice: this is the third
repair of the same fault, so the customer may request a refund
(WAR-POL-211 page 3, section 3.4). `T-2025-1031` similarly returns a
`GOODWILL RULE` refusal notice.

---

## 5. Data facts used by the tests

`service_tickets.csv` contains **35** tickets:

| Status | Count |
|---|---:|
| Open | 5 |
| In progress | 3 |
| Closed | 27 |
| **Active (Open + In progress)** | **8** |

Other verified facts:

- **8 rows have no usable error code**: 6 empty values + 2 `N/A`. Both are
  treated as “not recorded”, never as a fault code.
- **T-2025-1026** reports a burning smell, is **Open**, and triggers an
  immediate **P1 safety** escalation.
- **T-2025-1012** records the **third repair** of the same fault, which
  triggered a refund.
- **T-2025-1031** is a **second goodwill** request on a serial that already
  received goodwill, so it must be refused.

The CSV and the three PDFs are read-only. Rebuilding the index deletes only the
generated `data/chroma` directory.

---

## 6. Custom tools (Module A)

All three tools are created with LangChain's `@tool` decorator and are bound to
the real data sources.

| Tool | Arguments | Data source | Validation |
|---|---|---|---|
| `search_service_ticket` | `identifier` (ticket ID or serial) | `service_tickets.csv` | Empty, too long and not-found inputs return friendly errors; partial identifiers do not match |
| `count_tickets_by_status` | `status` (`Open`, `In progress`, `Closed`, `all`) | `service_tickets.csv` | Unknown status returns the allowed values |
| `search_knowledge_base` | `question` | Chroma / PDFs | Empty or over-long questions return friendly errors; refuses without evidence |

The agent is built with:

```python
create_agent(
    model=model,
    tools=AGENT_TOOLS,
    system_prompt=SYSTEM_PROMPT,
    name="after_sales_support_agent",
)
```

`ask_agent()` captures every `AIMessage.tool_calls` entry and pairs it with the
matching `ToolMessage` by `tool_call_id`. The Streamlit trace panel renders that
capture, so the tool evidence is real execution data, not a log written by hand.

---

## 7. RAG design (Module B)

1. **Load** all three PDFs with `pypdf`, one `Document` per page.
2. **Extract** text page by page; strip running headers/footers but keep the
   page number in metadata.
3. **Chunk** with `RecursiveCharacterTextSplitter` (900 characters, 150 overlap).
   LangChain copies `source`, `page`, `doc_code` and `chunk_index` to every chunk.
4. **Embed and store** in a persistent Chroma collection using cosine space.
   The manifest records PDF SHA-256 hashes and the embedding signature; a change
   triggers a safe rebuild instead of mixing incompatible vectors.
5. **Retrieve** top-k chunks and convert distance to relevance (`1 - distance`).
6. **Answer** with strict structured output:
   - `sufficient: bool`
   - `answer: str`
   - `used_sources: list[int]`
7. **Cite** only from Chroma metadata. The application builds the `Sources`
   block itself and rejects an answer that cites no valid evidence.
8. **Refuse** when relevance is below the threshold, a required attribute is
   missing, or the model marks the evidence insufficient.

Current index: **3 PDFs → 18 pages → 35 chunks**.

Offline sufficiency guard (extractive mode) is conservative: it requires
question-term coverage of at least 60%, refuses when an attribute such as
`default` is absent from the evidence, and only quotes real sentences. This is
why the `default Wi-Fi password` question refuses even though related words
appear in the reset section.

---

## 8. Routing and safety

Priority order in `src/router.py`:

1. **Safety** — smoke, burning smell, liquid, sparks, fire (English and
   Indonesian terms). Highest priority, even if the message also contains a
   ticket ID or a refund request.
2. **Human handoff** — refund approval, complaint, account/payment changes,
   ticket cancellation, request for a human.
3. **Ticket lookup** — explicit ticket ID or serial number.
4. **Ticket statistics** — count/status questions about the CSV.
5. **Knowledge base** — everything else.

The router is deterministic and makes no network call. It is a safety guard and
a latency/cost optimisation, not a replacement for the agent.

Safety and human-handoff messages are fixed policy text backed by genuine page
excerpts from FAQ-TS-212 page 6 and WAR-POL-211 page 6.

### Human escalation cases

The assistant explicitly says it **cannot** approve refunds, change accounts,
file complaints or cancel tickets. It points to the customer portal
(Mon–Fri, 08:00–18:00), telephone support for P1 business incidents, and
Customer relations / team leader for refund decisions and written complaints.

---

## 9. Streamlit interface (Module D)

The UI is a custom **pixel service-bench console**, not the default Streamlit
look. The stylesheet lives in `src/ui_theme.py`; all of its content is generated
from real CSV, Chroma and chat-service values.

The page starts with a pixel-art SmartHub gateway, live telemetry chips and a
ticker. Four tabs:

- **Chat** — chat input, example questions, route/mode badge, pixel source
  cards, tool trace, refusal/safety warnings.
- **Knowledge base** — index metrics, grounded Q&A form, raw retrieval
  explorer, indexed document cards.
- **Tickets** — status metrics plus a stacked status bar, filterable table,
  single-ticket lookup with deterministic flags, data-quality checks.
- **About** — architecture, module coverage and honest limitations.

The sidebar shows the active chat provider and plan, embedding provider, index
size and staleness, and offers **Clear chat**, **Rebuild index** and **Retry LLM
link**.

---

## 10. Tests

Run:

```powershell
pytest -q
```

Verified result for this build:

```text
66 passed, 18 warnings in 28.48s
```

The warnings are third-party deprecations from `langsmith` and `chromadb`, not
application failures.

Coverage highlights:

| Area | Tests |
|---|---|
| CSV facts | 35 rows, 5/3/27 counts, 8 missing codes, safety/refund/goodwill flags, invalid inputs |
| Tools | registration, ticket ID/serial lookup, not-found, validation, counts, citations, refusal |
| Agent | `create_agent` construction, trace pairing, real agent graph with a scripted model that triggers a real CSV tool |
| RAG | PDF loading, page metadata, chunking, Chroma persistence, retrieval of warranty and blink pages, grounded citations, metadata-only sources, refusal |
| Router | document/ticket/safety/human priority, identifier extraction, combined status filters |
| Chat service | safety, handoff, direct-tool fallback, agent path, RAG path, error path |
| Streamlit | app starts, metrics, chat tool execution, safety warning, ticket lookup, KB citation |

The live OpenRouter path requires the user's own free key, and the original
development OpenAI key was expired. Tests inject a fake chat model and exercise
the **real** `create_agent` graph, which performs a **real** tool call over the
CSV. This is stated here rather than claiming a live API success that did not
happen.

---

## 11. Configuration

| Variable | Default | Purpose |
|---|---|---|
| `OPENROUTER_API_KEY` | *(empty)* | Free OpenRouter chat key; preferred when set |
| `OPENROUTER_MODEL` | `nvidia/nemotron-3.5-super-vl:free` | Free tool-calling chat model |
| `OPENROUTER_FALLBACK_MODELS` | two free models | Tried if the primary free model is busy |
| `OPENROUTER_BASE_URL` | `https://openrouter.ai/api/v1` | OpenRouter OpenAI-compatible endpoint |
| `OPENAI_API_KEY` | *(empty)* | Native OpenAI fallback; also enables OpenAI embeddings |
| `OPENAI_MODEL` | `gpt-4o-mini` | Chat model when no OpenRouter key is set |
| `OPENAI_TEMPERATURE` | `0` | Deterministic answers |
| `OPENAI_BASE_URL` | *(empty)* | Optional OpenAI-compatible endpoint |
| `EMBEDDING_PROVIDER` | `auto` | `auto`, `openai` or `local`; OpenRouter never selects `openai` |
| `EMBEDDING_MODEL` | `text-embedding-3-small` | OpenAI embedding model |
| `RETRIEVAL_TOP_K` | `5` | Number of retrieved chunks (1–12) |
| `RAG_MIN_RELEVANCE` | *(empty)* | Override the provider-aware threshold |
| `MAX_QUESTION_CHARS` | `2000` | Input length limit |
| `LLM_TIMEOUT_SECONDS` | `60` | Request timeout |

Use `.env.example` as the template. Never commit `.env`; it is git-ignored.

---

## 12. Project structure

```text
02_After_Sales_Support_Assistant/
├─ app.py                         # Streamlit UI
├─ src/
│  ├─ config.py                   # settings, paths, domain constants
│  ├─ data_service.py             # read-only CSV access and flags
│  ├─ tools.py                    # three @tool functions
│  ├─ agent.py                    # create_agent + trace capture
│  ├─ embeddings.py               # OpenAI / ONNX MiniLM / hash fallback
│  ├─ ingest.py                   # PDF → chunks → Chroma
│  ├─ rag.py                      # grounded answers, citations, refusal
│  ├─ router.py                   # deterministic intent routing
│  ├─ ui_theme.py                 # pixel console stylesheet + HTML helpers
│  └─ chat_service.py             # one chat turn orchestration
├─ scripts/
│  ├─ build_index.py              # CLI index builder
│  ├─ capture_screenshots.py      # Playwright capture of the running app
│  └─ make_presentation.py        # generates the .pptx deliverable
├─ tests/                         # 66 pytest/AppTest tests
├─ data/                          # generated Chroma index + manifest
├─ screenshots/                   # real UI screenshots
├─ service_tickets.csv            # teacher data (unmodified)
├─ Product_Manual_SmartHub_X2__PRD-MAN-210.pdf
├─ Warranty_and_Service_Policy__WAR-POL-211.pdf
├─ Troubleshooting_Guide_and_FAQ__FAQ-TS-212.pdf
├─ requirements.txt
├─ .env.example
├─ README.md                      # this file
├─ TEACHER_README.md              # original teacher README, preserved verbatim
├─ BACA.md                        # Indonesian explanation + 15+ Q&A
├─ FINAL_REPORT.md                # actual results and verification
├─ PRESENTATION_GUIDE.md          # 5-minute speaker guide
├─ After_Sales_Support_Assistant.pptx
├─ PROJECT_ANALYSIS.md
└─ REQUIREMENTS_CHECKLIST.md
```

---

## 13. Troubleshooting

| Symptom | Cause / fix |
|---|---|
| `401 - Your API key has expired` | Replace `OPENAI_API_KEY`, or set a free `OPENROUTER_API_KEY`; with neither, the labelled offline extractive mode still works |
| `429` from OpenRouter | The free-model daily/minute limit was reached; wait, add a fallback model, or buy 10 credits to raise the daily cap |
| First query is slow | The ONNX MiniLM model (~80 MB) is being downloaded and cached |
| `No PDF files found` | Keep the three original PDFs in the project root |
| `Ticket dataset not found` | Keep `service_tickets.csv` in the project root |
| Index reports `stale` | The embedding configuration changed; run `python scripts/build_index.py --force` |
| `ModuleNotFoundError` | Activate `.venv` and run `pip install -r requirements.txt` |

---

## 14. Deliverables

1. **Source code** — runnable project in this directory.
2. **README.md** — this English document.
3. **After_Sales_Support_Assistant.pptx** — five-minute presentation with
   speaker notes.

Supporting documents: `BACA.md` (Indonesian, ≥15 Q&A), `FINAL_REPORT.md`,
`PRESENTATION_GUIDE.md`, `PROJECT_ANALYSIS.md`, `REQUIREMENTS_CHECKLIST.md`,
and real screenshots in `screenshots/`.

The original teacher `README.md` is preserved unchanged as
`TEACHER_README.md`; the PDFs and CSV were never edited.
