# Pack 02 - After-Sales Support Assistant

Scenario: a consumer electronics support desk for the SmartHub X2 home gateway.

## PDF documents (knowledge base, 6 pages each)

| File | Code | Pages 1-3 | Pages 4-6 |
|------|------|-----------|-----------|
| `Product_Manual_SmartHub_X2__PRD-MAN-210.pdf` | PRD-MAN-210 | 1 description, box contents, variants, 2 installation, LED basics, reset, 3 specifications, care, firmware | 4 ports, connectors and cabling, 5 LED behaviour and diagnostics, 6 accessories and compatibility |
| `Warranty_and_Service_Policy__WAR-POL-211.pdf` | WAR-POL-211 | 1 warranty periods and coverage, 2 exclusions and limits, 3 return window, repair process, priorities, refunds | 4 extended warranty and service plans, 5 spare parts and replacement policy, 6 escalation, goodwill and refund rules |
| `Troubleshooting_Guide_and_FAQ__FAQ-TS-212.pdf` | FAQ-TS-212 | 1 error codes E-01 to E-07, 2 symptom-based troubleshooting, 3 FAQ and contact | 4 error codes E-08 to E-12, 5 network and smart-home setup FAQ, 6 support channels and service levels |

## CSV data (`service_tickets.csv`, 35 tickets)

| Column | Meaning | Example |
|--------|---------|---------|
| `ticket_id` | Ticket identifier | `T-2025-1001` |
| `product` | Product name or model | `SH-X2-200` |
| `serial_number` | Serial number, encodes the manufacturing year | `SHX2-24-008731` |
| `purchase_date` | ISO date | `2024-02-11` |
| `error_code` | Code from FAQ-TS-212, may be empty | `E-07` |
| `symptom` | Customer description in free text | `Gateway reboots every 10 minutes` |
| `status` | `Open`, `In progress`, `Closed` | `Closed` |
| `resolution` | What the agent did | `Hardware replacement under warranty` |
| `closed_date` | ISO date, empty when not closed | `2024-07-08` |

## Data quality issues

- 8 tickets are still open or in progress (5 open, 3 in progress), so a "count
  open tickets" tool must handle several statuses.
- Eight tickets have an empty `error_code`: three are physical damage or
  configuration questions, not faults, so an empty code must not be treated as
  an error.
- T-2025-1026 reports a burning smell and is still open: the correct behaviour
  is an immediate escalation, not troubleshooting.
- T-2025-1012 records the third repair of the same fault, which triggered a
  refund; T-2025-1031 shows a second goodwill request on a serial that already
  received goodwill.

## Example questions

1. "What is the warranty period of the gateway?" (WAR-POL-211 page 1)
2. "What does three short red blinks after a firmware update mean?" (PRD-MAN-210 page 5)
3. "How many tickets are open and how many are in progress?" (CSV query)
4. "What is the default Wi-Fi password?" (no evidence: must refuse)
