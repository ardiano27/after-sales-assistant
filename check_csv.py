import csv
from collections import Counter
with open("service_tickets.csv", encoding="utf-8") as f:
    rows = list(csv.DictReader(f))
print("rows:", len(rows))
print("status:", Counter(r["status"] for r in rows))
blank = [r for r in rows if r["error_code"].strip()=="" or r["error_code"].strip().upper() in ("N/A","NA")]
print("blank/N/A error_code:", len(blank), [r["ticket_id"] for r in blank])
print("serials:", len(set(r["serial_number"] for r in rows)))
dup = [k for k,v in Counter(r["serial_number"] for r in rows).items() if v>1]
print("duplicate serials:", dup)
for tid in ["T-2025-1026","T-2025-1012","T-2025-1031"]:
    print(tid, [r for r in rows if r["ticket_id"]==tid])
