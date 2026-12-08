# Presentation Guide — After-Sales Support Assistant

**Deck:** `After_Sales_Support_Assistant.pptx` (10 slides, 16:9)
**Target length:** 5 minutes (≈30 seconds per slide)
**Language:** English
**Speaker notes:** every slide already contains notes in PowerPoint. This guide
is the printable version, plus the live-demo plan and likely questions.

---

## Before you start

1. Open a terminal in the project folder and activate the environment:

   ```powershell
   .\.venv\Scripts\Activate.ps1
   ```

2. Start the app in offline mode so no API key is needed:

   ```powershell
   $env:EMBEDDING_PROVIDER = "local"
   $env:OPENAI_API_KEY = ""
   streamlit run app.py
   ```

3. Leave the app open at <http://localhost:8501> and keep this deck on a second
   screen or window.

4. Run the tests once before presenting so you can state the result honestly:

   ```powershell
   pytest -q
   ```

---

## Timing plan

| Slide | Topic | Time | Running |
|---|---|---:|---:|
| 1 | Title and scope | 0:25 | 0:25 |
| 2 | The four behaviours | 0:35 | 1:00 |
| 3 | Architecture | 0:40 | 1:40 |
| 4 | Module A — tool calling | 0:35 | 2:15 |
| 5 | Module B — RAG | 0:35 | 2:50 |
| 6 | Safety and routing | 0:30 | 3:20 |
| 7 | Interface (screenshot) | 0:25 | 3:45 |
| 8 | Evidence (trace + flag) | 0:25 | 4:10 |
| 9 | Results and limitations | 0:30 | 4:40 |
| 10 | Conclusion and demo | 0:20 | 5:00 |

If you are running late, compress slides 2 and 6. Never cut slide 9 — the
honest limitation statement is part of the grade.

---

## Slide-by-slide script

### Slide 1 — Title (0:25)

> “Good morning. This is the After-Sales Support Assistant for the SmartHub X2
> gateway. It answers from the three supplied documents, looks up real service
> tickets, refuses when the evidence is missing, and escalates safety cases.
> It implements Module A, Module B and Module D. Module C was intentionally
> left out.”

### Slide 2 — The four behaviours (0:35)

> “Four behaviours matter. Document answers must be grounded and cited. Ticket
> questions must use real tools over the CSV — 35 tickets, 5 open, 3 in
> progress, 27 closed. Safety language must short-circuit normal
> troubleshooting. And the assistant must admit what it cannot do instead of
> pretending.”

### Slide 3 — Architecture (0:40)

> “A deterministic router sits in front of two real capabilities. Safety runs
> first, then human handoff, then ticket lookup, then statistics, then the
> knowledge base. Ticket questions go to `create_agent` with three tools.
> Document questions bypass the agent and go straight to RAG, because that
> guarantees the Sources block is built from Chroma metadata and cannot be
> paraphrased away by a model.”

### Slide 4 — Module A (0:35)

> “Module A has three custom `@tool` functions: ticket lookup, status counting
> and a knowledge-base tool. The agent is built with LangChain `create_agent`.
> We capture the tool name, JSON arguments and raw output by pairing tool calls
> with tool messages. The test suite runs the real agent graph with a scripted
> model that performs a real CSV tool call.”

### Slide 5 — Module B (0:35)

> “Module B loads the three PDFs, extracts text page by page, splits into 35
> chunks with 900 characters and 150 overlap, embeds them into Chroma, and
> retrieves the top-k. The model must return which evidence numbers it used.
> The application then builds the Sources block itself from metadata, so a
> filename or page number cannot be invented. If evidence is weak, the answer
> is refused.”

### Slide 6 — Safety and routing (0:30)

> “The router is a safety guard, not a replacement for the agent. Safety always
> wins — even when the same message mentions a ticket or a refund. Safety and
> handoff messages are fixed policy text backed by real page excerpts: FAQ-TS-212
> page 6 and WAR-POL-211 page 6.”

### Slide 7 — Interface (0:25)

> “This is a real screenshot. The user asked for the warranty period. The answer
> shows 24 months, and the Sources block lists the warranty PDF page 1, then
> page 4 as corroboration. The route and mode are visible, and the source panel
> shows the exact excerpt. In this environment there is no working API key, so
> the mode is labelled `extractive` instead of pretending an LLM answered.”

### Slide 8 — Evidence (0:25)

> “Two pieces of real evidence. On the left, the statistics question executed
> `count_tickets_by_status` with `status: all`; the trace shows the JSON
> arguments and the raw output. On the right, ticket T-2025-1026 contains a
> burning smell and is open, so the app derives a safety escalation flag. Both
> panels come from real execution.”

### Slide 9 — Results (0:30)

> “Verified results: 66 tests pass, 35 ticket rows, 5 open, 3 in progress, 27
> closed, 18 PDF pages and 35 Chroma chunks. One limitation is important: the
> OpenAI key available during development was expired, so live LLM answers could
> not be demonstrated. The app labels its offline extractive mode clearly, and
> the real agent graph is still tested with a scripted model. Nothing in this
> deck is invented.”

### Slide 10 — Conclusion (0:20)

> “To conclude: real tool calling, grounded RAG with page citations, and
> safety-first routing, all visible in the interface. Thank you — I’m happy to
> take questions or run the demo.”

---

## Live demo (2 minutes, only if time allows)

Do these in order; each one proves a different requirement.

1. **Warranty (RAG + citation).** Click the example
   “What is the warranty period of the gateway?”. Point at **24 months** and at
   the **Sources** block showing `WAR-POL-211` page 1.
2. **Ticket statistics (tool call).** Click
   “How many tickets are open and how many are in progress?”. Expand **Tool
   execution trace** and show `count_tickets_by_status({"status": "all"})` and
   the raw output `Total tickets: 35`, `Open: 5`, `In progress: 3`,
   `Closed: 27`.
3. **Safety escalation.** Type
   “There is a burning smell coming from the gateway”. Show the red safety
   warning: switch off, unplug, P1 case, no normal troubleshooting.
4. **Refusal.** Type “What is the default Wi-Fi password?”. Show the explicit
   refusal instead of a guessed password.
5. **Tickets tab (optional).** Look up `T-2025-1026` and show the deterministic
   `SAFETY ESCALATION` notice and the refund rule on `T-2025-1012`.

If the app is slow on the first question, that is the ONNX MiniLM model loading
(~80 MB, cached after the first run). Mention it instead of clicking repeatedly.

---

## Likely questions and short answers

**“Why not send everything through the agent?”**
Citations must be exact. Document answers go straight to RAG so the Sources
block is assembled from Chroma metadata, not from model text. The
knowledge-base tool is still on the agent for mixed questions.

**“How do you know the tool actually ran?”**
`ask_agent()` pairs every `AIMessage.tool_calls` entry with the matching
`ToolMessage` by `tool_call_id`. The UI renders that captured data. The test
`test_real_agent_graph_calls_a_real_tool` runs the real graph and a real CSV
call.

**“Is the RAG answer generated or copied?”**
With a valid API key it is generated under strict structured output and must
list the evidence indices it used. Without a key the app uses a clearly labelled
extractive mode that quotes real sentences. It never claims to be an LLM answer
when it is not.

**“How do you prevent hallucinated page numbers?”**
The model never writes the Sources block. It returns integer indices; the app
maps them to the original chunks and prints `source` and `page` from metadata.
An answer with no valid citation is rejected.

**“What happens with smoke or liquid?”**
The router detects it before any model call and returns fixed policy text:
switch off, unplug, do not open the case, P1 escalation. It also cites
FAQ-TS-212 page 6.

**“Why is the API key not working?”**
The key available during development was expired; live calls returned
`401 - Your API key has expired`. That is documented in `README.md`,
`BACA.md` and `FINAL_REPORT.md` rather than hidden. The offline mode and the
fake-model tests cover the logic.

**“Did you modify the teacher’s files?”**
No. `service_tickets.csv` and the three PDFs are unchanged; SHA-256 checksums
are recorded in `FINAL_REPORT.md`. The teacher README was copied verbatim to
`TEACHER_README.md` and matches the original hash.

**“Why is Module C missing?”**
It was optional. The task sheet allows choosing modules; only A, B and D were
implemented. No LangGraph graph, node, state or checkpointer is authored here.
The `langgraph` package is installed only because LangChain 1.x's `create_agent`
depends on it internally.

**“How many tests and what do they cover?”**
66 tests: CSV facts, tools, agent construction and the real graph, RAG loading
and citations, refusal, routing priority, chat orchestration, and Streamlit
`AppTest` UI flows. Result: `66 passed, 18 warnings`; the warnings are
third-party deprecations from `langsmith` and `chromadb`.

---

## Delivery tips

- Say the number **66 tests** only after you have run `pytest -q` yourself.
- Say **“extractive mode”** when showing offline answers; do not call it an LLM
  answer.
- Point at the **filename and page** every time you show a document answer.
- Keep the safety slide factual: unplug, do not open, P1 — no improvising.
- If a live step fails, switch to the screenshots in `screenshots/` and explain
  what the step proves. Do not claim a success that did not happen.
