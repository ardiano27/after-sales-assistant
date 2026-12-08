# BACA.md — Panduan Memahami After-Sales Support Assistant

Dokumen ini menjelaskan cara kerja proyek **After-Sales Support Assistant untuk
SmartHub X2** dalam bahasa Indonesia. Isinya disusun untuk menjawab pertanyaan
dosen saat presentasi dan untuk membantu pembaca memahami kode.

> Semua PDF dan data tiket adalah **data simulasi untuk pelatihan**. Aplikasi
> tidak pernah mengarang tiket, nomor halaman, atau jawaban.

---

## 1. Ringkasan singkat

Aplikasi ini adalah asisten *after-sales* untuk gateway SmartHub X2. Pengguna
bisa bertanya lewat antarmuka Streamlit. Pertanyaan akan dirutekan ke salah satu
dari lima jalur:

1. **Safety escalation** — laporan asap, bau terbakar, cairan, percikan, api.
2. **Human handoff** — refund, komplain, perubahan akun, pembatalan tiket.
3. **Ticket lookup** — pertanyaan tentang satu tiket atau nomor seri.
4. **Ticket statistics** — jumlah tiket per status.
5. **Knowledge base (RAG)** — pertanyaan produk, garansi, troubleshooting, FAQ.

Jalur tiket memakai **agent** `create_agent` dengan tiga tool `@tool`. Jalur
dokumen memakai **RAG** di atas Chroma. Semua jawaban dokumen menampilkan nama
file dan nomor halaman. Jika bukti tidak cukup, aplikasi **menolak menjawab**.

---

## 2. Cara menjalankan

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env

# Mode offline, tanpa API key:
python scripts/build_index.py --offline
streamlit run app.py

# Menjalankan pengujian:
pytest -q
```

Jika punya **API key OpenRouter gratis** (disarankan), isi `OPENROUTER_API_KEY`
di `.env`; model default `nvidia/nemotron-3.5-super-vl:free` mendukung tool
calling dan structured output. Embedding tetap lokal (`EMBEDDING_PROVIDER=local`)
karena OpenRouter tidak melayani model embedding proyek ini. API key OpenAI
native tetap didukung sebagai fallback. Setelah mengubah key, restart Streamlit;
untuk embedding OpenAI jalankan juga `python scripts/build_index.py --force`.

---

## 3. Struktur folder penting

| File | Fungsi |
|---|---|
| `app.py` | Antarmuka Streamlit (Chat, Knowledge base, Tickets, About) |
| `src/config.py` | Konfigurasi, path, daftar status, kata kunci safety |
| `src/data_service.py` | Membaca CSV, validasi, hitung status, flag tiket |
| `src/tools.py` | Tiga tool `@tool` |
| `src/agent.py` | Membangun agent dan menangkap tool trace |
| `src/ingest.py` | PDF → teks per halaman → chunk → Chroma |
| `src/rag.py` | Jawaban grounded, sitasi, refusal |
| `src/router.py` | Klasifikasi intent yang deterministik |
| `src/ui_theme.py` | Tema pixel console + helper HTML untuk UI |
| `src/chat_service.py` | Orkestrasi satu giliran chat |
| `tests/` | 66 tes otomatis |
| `service_tickets.csv` | Sumber tiket satu-satunya (read-only) |
| `TEACHER_README.md` | README asli dari dosen, disimpan apa adanya |

---

## 4. Alur satu pertanyaan

```text
Pertanyaan
   │
   ▼
router.py (deterministik, tanpa LLM)
   ├─ safety?      → pesan eskalasi + kutipan FAQ-TS-212 hlm. 6
   ├─ human only?  → pesan handoff + kutipan kebijakan
   ├─ tiket?       → agent create_agent → tool CSV
   └─ dokumen?     → rag.py → Chroma → jawaban + sitasi
   │
   ▼
chat_service.py mengembalikan ChatResult
   │
   ▼
app.py menampilkan jawaban, sumber, tool trace, status
```

Router sengaja tidak memakai LLM. Tujuannya: kasus safety tidak boleh bergantung
pada tebakan model, dan biaya/latensi pertanyaan sederhana tetap rendah.

---

## 5. Fakta data yang harus diketahui

- Total tiket: **35**
- **Open: 5**
- **In progress: 3**
- **Closed: 27**
- **Active (Open + In progress): 8**
- **8 tiket tanpa kode error yang bisa dipakai**: 6 kosong + 2 `N/A`.
  Keduanya dianggap “tidak tercatat”, bukan kode kesalahan.
- **T-2025-1026**: bau terbakar, status **Open** → wajib eskalasi P1.
- **T-2025-1012**: perbaikan ketiga untuk gangguan yang sama → aturan refund.
- **T-2025-1031**: permintaan goodwill kedua pada serial yang sudah pernah
  mendapat goodwill → harus ditolak.

---

## 6. Tanya–jawab gaya dosen (18 pertanyaan)

### Q1. Apa tujuan aplikasi ini?

Membantu tim after-sales menjawab pertanyaan pelanggan tentang produk, garansi,
troubleshooting, dan tiket servis. Aplikasi harus **grounded**: jawaban dokumen
hanya boleh berasal dari tiga PDF yang diberikan, dan jawaban tiket hanya boleh
berasal dari `service_tickets.csv`.

### Q2. Modul apa saja yang diimplementasikan?

- **Modul A**: tool calling dengan tiga `@tool` dan `create_agent`.
- **Modul B**: RAG (PDF → chunk → Chroma → retrieval → jawaban + sitasi).
- **Modul D**: antarmuka Streamlit yang menjalankan logika nyata.
- **Modul C (LangGraph)**: sengaja **tidak** diimplementasikan, sesuai izin
  tugas. Tidak ada graph, node, state, atau checkpointer LangGraph yang dibuat.
  Paket `langgraph` hanya ikut terpasang sebagai dependensi transitif LangChain
  1.x karena `create_agent` memakainya secara internal; itu bukan implementasi
  Modul C.

### Q3. Mengapa ada tiga tool, padahal minimal dua?

Tiga tool memisahkan tanggung jawab dengan jelas:

```python
@tool
def search_service_ticket(identifier: str) -> str:
    """Find a service ticket by exact ticket ID or serial number."""
    ...

@tool
def count_tickets_by_status(status: str = "all") -> str:
    """Count service tickets by status in the real CSV dataset."""
    ...

@tool
def search_knowledge_base(question: str) -> str:
    """Answer a product, warranty, troubleshooting or policy question..."""
    ...
```

Dengan begitu agent bisa memilih tool yang tepat, dan setiap tool punya
validasi input serta pesan error yang ramah.

### Q4. Bagaimana agent dibuat?

```python
return create_agent(
    model=model,
    tools=AGENT_TOOLS,
    system_prompt=SYSTEM_PROMPT,
    name="after_sales_support_agent",
)
```

`build_agent(model=None)` bisa menerima model palsu untuk pengujian, sehingga
tes tetap bisa menjalankan **graph agent yang asli** tanpa memanggil API.

### Q5. Bagaimana bukti tool call ditampilkan?

`ask_agent()` membaca seluruh pesan hasil agent. Setiap `AIMessage.tool_calls`
dipasangkan dengan `ToolMessage` berdasarkan `tool_call_id`:

```python
for call in getattr(message, "tool_calls", []) or []:
    execution = ToolExecution(
        tool=str(call.get("name", "unknown")),
        args=dict(call.get("args", {}) or {}),
        call_id=str(call.get("id", "")),
    )
```

Hasilnya adalah `ToolExecution(tool, args, output)` yang ditampilkan di panel
**Tool execution trace** pada Streamlit. Ini bukti eksekusi nyata, bukan log
yang ditulis manual.

### Q6. Bagaimana CSV dibaca dan divalidasi?

`src/data_service.py` membaca file setiap kali dibutuhkan, tanpa cache dan tanpa
menulis:

```python
with csv_path.open("r", encoding="utf-8-sig", newline="") as handle:
    reader = csv.DictReader(handle)
    columns = set(reader.fieldnames or [])
    missing = REQUIRED_COLUMNS - columns
    if missing:
        raise DataError(...)
```

Kolom yang wajib ada diperiksa. Baris tanpa `ticket_id` dianggap error. `N/A`
dinormalisasi menjadi `None`:

```python
_EMPTY_CODE_VALUES = {"", "N/A", "NA", "NONE", "NULL", "-", "UNKNOWN"}
```

### Q7. Bagaimana status tiket dihitung?

`status_counts()` menghitung setiap status dan menambahkan gabungan:

```python
counts["Active"] = counts["Open"] + counts["In progress"]
counts["Total"] = len(rows)
```

Hasilnya: `Open: 5`, `In progress: 3`, `Closed: 27`, `Active: 8`,
`Total: 35`.

### Q8. Bagaimana PDF diproses?

Tiga tahap di `src/ingest.py`:

1. `load_pdf_pages()` mengekstrak teks per halaman dengan `pypdf`.
2. `split_pages()` memotong teks dengan `RecursiveCharacterTextSplitter`
   (900 karakter, overlap 150).
3. `build_vector_store()` menyimpan chunk ke Chroma.

Metadata penting tetap menempel pada setiap chunk:

```python
metadata={
    "source": pdf_path.name,
    "page": number,
    "doc_code": _doc_code(pdf_path.name),
    "chunk_index": index,
}
```

### Q9. Mengapa nomor halaman tidak hilang setelah chunking?

Karena metadata ditempel sebelum split. LangChain menyalin metadata ke setiap
chunk turunan. Tes `test_chunking_preserves_page_metadata` memeriksa bahwa semua
chunk memiliki `source`, `page`, `doc_code`, dan `chunk_index`.

### Q10. Bagaimana Chroma dibangun dan dijaga konsisten?

`build_vector_store()` membuat collection dengan cosine space. Manifest
menyimpan hash PDF dan signature embedding. Jika signature berubah, index
dibangun ulang agar vektor dari model berbeda tidak tercampur.

```python
manifest = {
    "embedding_signature": signature,
    "collection": COLLECTION_NAME,
    "chunk_count": len(chunks),
    "page_count": len(pages),
    "documents": _document_hashes(),
    ...
}
```

### Q11. Bagaimana retrieval bekerja?

`retrieve()` memanggil Chroma:

```python
raw = active_store.similarity_search_with_score(question.strip(), k=top_k)
relevance = max(0.0, min(1.0, 1.0 - float(distance)))
```

Karena collection memakai cosine space, `distance` kecil berarti mirip. Nilai
`relevance` inilah yang ditampilkan di UI.

### Q12. Bagaimana sitasi dijamin berasal dari metadata, bukan dari model?

Model diminta mengembalikan `used_sources` berupa nomor bukti. Aplikasi kemudian
mengambil chunk asli dan membangun blok Sources sendiri:

```python
used_chunks = [retrieved[i - 1] for i in indices]
sources = _sources(used_chunks)
return RagAnswer(
    answer=_with_citations(grounded.answer, sources),
    sources=sources,
    ...
)
```

Jika model menulis nama file palsu di teks jawaban, nama itu tidak masuk ke
daftar `sources`. Tes `test_citations_come_from_metadata_not_model_text`
membuktikan hal ini.

### Q13. Kapan aplikasi menolak menjawab?

Ada beberapa kondisi:

- relevansi tertinggi di bawah threshold;
- model menyatakan `sufficient=false`;
- model tidak menyitir bukti valid;
- pada mode extractive, cakupan kata kunci kurang dari 60%;
- atribut yang diminta (misalnya `default`) tidak ada di bukti.

Contoh nyata: “What is the default Wi-Fi password?” → **refused**. Dokumen
memang menyebut Wi-Fi dan password pada bagian reset, tetapi tidak pernah
menyatakan password default, jadi aplikasi tidak boleh mengarang.

### Q14. Bagaimana kasus safety ditangani?

`router.is_safety_escalation()` memeriksa kata seperti `smoke`, `burning smell`,
`liquid`, `sparks`, `fire`, juga padanan Indonesia seperti `bau terbakar`,
`asap`, `cairan`. Pemeriksaan ini dilakukan **sebelum** routing lain.

Jawaban safety adalah teks kebijakan tetap yang disertai kutipan asli dari
FAQ-TS-212 halaman 6: matikan unit, cabut dari stopkontak, jangan buka casing,
dan buka tiket P1. Troubleshooting biasa sengaja dilewati.

### Q15. Bagaimana permintaan yang butuh manusia ditangani?

Pola seperti “I want a refund”, “file a complaint”, “cancel my ticket”, atau
“speak to a human” diarahkan ke **human handoff**. Aplikasi mengatakan terus
terang bahwa ia tidak bisa menyetujui refund atau mengubah akun. Ia menunjukkan
kanal resmi: portal pelanggan, telepon untuk insiden P1 bisnis, dan Customer
relations untuk keputusan refund/komplain tertulis.

### Q16. Bagaimana UI menampilkan sumber dan tool trace?

Di `app.py`, setiap jawaban asisten menyimpan:

```python
"sources": [asdict(source) for source in result.sources],
"trace": [asdict(execution) for execution in result.tool_trace],
```

`_render_sources()` menampilkan kartu sumber pixel berisi nama file, halaman,
kode dokumen, skor, dan kutipan. `_render_trace()` menampilkan nama tool,
argumen JSON, dan output mentah. Jika jawaban ditolak, UI menampilkan `st.error`;
jika safety/handoff, `st.warning`.

### Q17. Bagaimana pengujian dilakukan?

```text
66 passed, 18 warnings in 28.48s
```

Tes mencakup:

- fakta CSV (35 baris, 5/3/27, 8 kode kosong, flag safety/refund/goodwill);
- tool (lookup, validasi, hitung status, sitasi, refusal);
- agent (`create_agent`, trace, graph asli dengan model scripted yang memanggil
  tool CSV asli);
- RAG (load PDF, metadata halaman, chunk, Chroma, retrieval, sitasi, refusal);
- router (prioritas safety, human, tiket, dokumen);
- chat service (direct-tool fallback, agent, RAG, error);
- Streamlit `AppTest` (aplikasi berjalan, metrik, chat, safety, lookup, sitasi).

### Q18. Apa keterbatasan yang harus jujur disampaikan?

1. Chat LLM memakai **OpenRouter free tier** secara default. Model gratis
   memiliki rate limit global (20 request/menit; 50/hari sampai akun membeli 10
   kredit). Jika model sedang sibuk, fallback gratis dicoba otomatis. Untuk
   panggilan live, pengguna harus mengisi API key sendiri.
2. `OPENAI_API_KEY` di lingkungan pengembangan lama **kedaluwarsa**; panggilan
   live mengembalikan `401 - Your API key has expired`. Karena itu demo memakai
   **offline extractive mode** yang diberi label jelas.
3. Jalur LLM tetap diuji memakai model palsu pada graph `create_agent` asli,
   sehingga logika agent dan tool tetap tervalidasi.
4. Model embedding offline (ONNX MiniLM) diunduh sekali (~80 MB). Jika gagal,
   aplikasi memakai hash embedding leksikal dan menampilkan peringatan.
4. Data adalah simulasi; aplikasi tidak boleh dipakai untuk keputusan produksi.
5. Modul C (LangGraph) tidak dibuat, sesuai lingkup yang dipilih.

---

## 7. Kutipan kode kunci (ringkasan)

**Validasi input tool:**

```python
if not isinstance(identifier, str):
    return "ERROR: The ticket identifier must be text..."
if not cleaned:
    return "ERROR: Please provide a ticket ID..."
if len(cleaned) > MAX_IDENTIFIER_LENGTH:
    return "ERROR: That identifier is too long..."
```

**Refusal yang eksplisit:**

```python
REFUSAL_MESSAGE = (
    "I cannot answer this from the supplied documents. The knowledge base does "
    "not contain enough evidence to answer the question, so I will not guess. "
    "Please rephrase the question, or escalate to a human support agent if you "
    "need an authoritative answer."
)
```

**Prioritas safety:**

```python
if is_safety_escalation(text):
    return Route.SAFETY_ESCALATION
if is_human_handoff(text):
    return Route.HUMAN_HANDOFF
if is_ticket_lookup(text):
    return Route.TICKET_LOOKUP
if is_ticket_stats(text):
    return Route.TICKET_STATS
return Route.KNOWLEDGE_BASE
```

---

## 8. Kesimpulan

Proyek ini menunjukkan tiga hal utama:

1. **Tool calling yang nyata** — agent memanggil tool yang membaca CSV asli, dan
   bukti eksekusinya ditampilkan.
2. **RAG yang grounded** — jawaban hanya dari PDF, dengan sitasi file dan
   halaman yang dibangun dari metadata Chroma, serta refusal saat bukti kurang.
3. **Keamanan dan kejujuran** — kasus safety dieskalasi lebih dulu, permintaan
   yang butuh manusia diserahkan, dan keterbatasan API key dilaporkan apa adanya.

Dengan demikian aplikasi memenuhi Modul A, B, dan D, serta tidak berpura-pura
mengerjakan Modul C.
