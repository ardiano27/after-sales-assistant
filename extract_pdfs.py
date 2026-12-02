from pypdf import PdfReader
import glob, io
out = io.open("pdf_dump.txt", "w", encoding="utf-8")
for f in sorted(glob.glob("*.pdf")):
    r = PdfReader(f)
    out.write("="*80 + "\n")
    out.write(f"FILE: {f} PAGES: {len(r.pages)}\n")
    for i,p in enumerate(r.pages, 1):
        out.write(f"\n--- PAGE {i} ---\n")
        out.write(p.extract_text() or "")
        out.write("\n")
out.close()
print("done")
