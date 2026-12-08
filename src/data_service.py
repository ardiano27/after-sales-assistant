"""Read-only access to the teacher-provided ``service_tickets.csv``.

The CSV is the single source of truth for tickets.  Nothing in this module
invents, caches or modifies ticket records; every function reads the file from
disk.  With 35 rows this is cheap and keeps the tests honest.

Data-quality rules implemented here:
* empty strings and ``N/A`` both mean "no error code recorded";
* a missing error code is never treated as a fault by itself;
* a burning smell / smoke / liquid is a safety escalation, not ordinary
  troubleshooting;
* the T-2025-1012 refund and T-2025-1031 goodwill resolutions are surfaced.
"""

from __future__ import annotations

import csv
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Iterable

from src.config import (
    CSV_PATH,
    SAFETY_TERMS,
    STATUS_ALIASES,
    VALID_STATUSES,
)

REQUIRED_COLUMNS = {
    "ticket_id",
    "product",
    "serial_number",
    "purchase_date",
    "error_code",
    "symptom",
    "status",
    "resolution",
    "closed_date",
}

_EMPTY_CODE_VALUES = {"", "N/A", "NA", "NONE", "NULL", "-", "UNKNOWN"}


class DataError(RuntimeError):
    """Raised when the ticket dataset cannot be read safely."""


class InputValidationError(ValueError):
    """Raised when a user-supplied filter or identifier is invalid."""


@dataclass(frozen=True)
class Ticket:
    """One row of ``service_tickets.csv``, with whitespace cleaned."""

    ticket_id: str
    product: str
    serial_number: str
    purchase_date: str
    error_code: str
    symptom: str
    status: str
    resolution: str
    closed_date: str

    def to_dict(self) -> dict[str, str]:
        """Return the ticket as a plain dictionary (useful for the UI)."""
        return asdict(self)


def _clean(value: str | None) -> str:
    return (value or "").strip()


def normalise_error_code(value: str | None) -> str | None:
    """Return a normalised error code, or ``None`` when no code is recorded.

    ``N/A`` is not an error code; it is a deliberate "not applicable / not
    recorded" marker used by the teacher's dataset.
    """
    code = _clean(value).upper()
    if code in _EMPTY_CODE_VALUES:
        return None
    return code


def has_error_code(ticket: Ticket) -> bool:
    """Return True only when the ticket has a real error code."""
    return normalise_error_code(ticket.error_code) is not None


def load_tickets(path: Path | str | None = None) -> list[Ticket]:
    """Load and validate all ticket rows from the CSV.

    Parameters
    ----------
    path:
        Optional alternative CSV path (used by tests).  Defaults to the
        teacher-provided file.

    Raises
    ------
    DataError
        If the file is missing, unreadable, has the wrong columns, or contains
        a row without a ticket ID.
    """
    csv_path = Path(path) if path else CSV_PATH
    if not csv_path.exists():
        raise DataError(
            f"Ticket dataset not found at {csv_path}. "
            "Keep service_tickets.csv in the project root."
        )

    try:
        with csv_path.open("r", encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle)
            columns = set(reader.fieldnames or [])
            missing = REQUIRED_COLUMNS - columns
            if missing:
                raise DataError(
                    "service_tickets.csv is missing required column(s): "
                    + ", ".join(sorted(missing))
                )
            tickets: list[Ticket] = []
            for line_number, row in enumerate(reader, start=2):
                ticket_id = _clean(row.get("ticket_id"))
                if not ticket_id:
                    raise DataError(
                        f"service_tickets.csv row {line_number} has no ticket_id."
                    )
                tickets.append(
                    Ticket(
                        ticket_id=ticket_id,
                        product=_clean(row.get("product")),
                        serial_number=_clean(row.get("serial_number")),
                        purchase_date=_clean(row.get("purchase_date")),
                        error_code=_clean(row.get("error_code")),
                        symptom=_clean(row.get("symptom")),
                        status=_clean(row.get("status")),
                        resolution=_clean(row.get("resolution")),
                        closed_date=_clean(row.get("closed_date")),
                    )
                )
    except UnicodeDecodeError as exc:
        raise DataError(
            "service_tickets.csv is not valid UTF-8. Re-save it as UTF-8."
        ) from exc
    except OSError as exc:
        raise DataError(f"Could not read service_tickets.csv: {exc}") from exc

    if not tickets:
        raise DataError("service_tickets.csv contains no ticket rows.")
    return tickets


def canonical_status(status: str | None) -> str:
    """Convert a user status filter to ``Open``, ``In progress``, ``Closed`` or ``all``.

    The comparison is case-insensitive and accepts common spellings such as
    ``in_progress`` and ``in-progress``.
    """
    if status is None:
        return "all"
    key = " ".join(_clean(status).lower().replace("_", " ").split())
    canonical = STATUS_ALIASES.get(key)
    if canonical is None:
        allowed = "Open, In progress, Closed, all"
        raise InputValidationError(
            f"Unknown status {status!r}. Allowed values are: {allowed}."
        )
    return canonical


def status_counts(tickets: Iterable[Ticket] | None = None) -> dict[str, int]:
    """Return counts for every status plus total and active totals."""
    rows = list(tickets) if tickets is not None else load_tickets()
    counts = {status: 0 for status in VALID_STATUSES}
    for ticket in rows:
        if ticket.status in counts:
            counts[ticket.status] += 1
    counts["Active"] = counts["Open"] + counts["In progress"]
    counts["Total"] = len(rows)
    return counts


def count_tickets(
    status: str | None = "all", tickets: Iterable[Ticket] | None = None
) -> int:
    """Count tickets for one status, or all tickets when ``status='all'``."""
    canonical = canonical_status(status)
    rows = list(tickets) if tickets is not None else load_tickets()
    if canonical == "all":
        return len(rows)
    return sum(1 for ticket in rows if ticket.status == canonical)


def filter_tickets(
    status: str | None = "all", tickets: Iterable[Ticket] | None = None
) -> list[Ticket]:
    """Return tickets matching a status filter, preserving CSV order."""
    canonical = canonical_status(status)
    rows = list(tickets) if tickets is not None else load_tickets()
    if canonical == "all":
        return rows
    return [ticket for ticket in rows if ticket.status == canonical]


def find_tickets(
    identifier: str, tickets: Iterable[Ticket] | None = None
) -> list[Ticket]:
    """Find tickets by exact ticket ID or exact serial number.

    The match is case-insensitive but exact; partial identifiers deliberately do
    not match, so a mistyped number never returns the wrong customer's ticket.
    """
    if not isinstance(identifier, str):
        raise InputValidationError(
            "The identifier must be text, for example T-2025-1001."
        )
    cleaned = identifier.strip()
    if not cleaned:
        raise InputValidationError(
            "Please provide a ticket ID (for example T-2025-1001) "
            "or a serial number (for example SHX2-24-008731)."
        )
    if len(cleaned) > 64:
        raise InputValidationError(
            "The identifier is too long. Ticket IDs look like T-2025-1001 and "
            "serial numbers look like SHX2-24-008731."
        )

    needle = cleaned.casefold()
    rows = list(tickets) if tickets is not None else load_tickets()
    return [
        ticket
        for ticket in rows
        if ticket.ticket_id.casefold() == needle
        or ticket.serial_number.casefold() == needle
    ]


def is_safety_ticket(ticket: Ticket) -> bool:
    """Return True when the ticket text describes a safety-critical symptom."""
    text = f"{ticket.symptom} {ticket.resolution}".lower()
    return any(term in text for term in SAFETY_TERMS)


def ticket_flags(ticket: Ticket) -> list[str]:
    """Return deterministic notices that the tool/UI must show for a ticket.

    These notices are derived from the CSV row and the supplied policy rules;
    they are not model-generated.
    """
    flags: list[str] = []
    symptom = ticket.symptom.lower()
    resolution = ticket.resolution.lower()

    if is_safety_ticket(ticket):
        flags.append(
            "SAFETY ESCALATION: the customer reports smoke, a burning smell or "
            "liquid. Tell the customer to switch the unit off, unplug it and not "
            "open the case. Open a P1 ticket immediately; do not give ordinary "
            "troubleshooting steps (FAQ-TS-212 page 6)."
        )

    if "third repair" in resolution or "refund approved" in resolution:
        flags.append(
            "REFUND RULE: this is the third repair of the same fault, so the "
            "customer may request a refund of the purchase price "
            "(WAR-POL-211 page 3, section 3.4)."
        )

    if "goodwill" in resolution or "goodwill" in symptom:
        if "refused" in resolution or "already granted" in resolution:
            flags.append(
                "GOODWILL RULE: goodwill was already granted on this serial "
                "number, so a second goodwill request must be refused "
                "(WAR-POL-211 page 6, section 6.2)."
            )
        else:
            flags.append(
                "GOODWILL: check WAR-POL-211 page 6 before promising a free "
                "out-of-warranty repair; goodwill is never granted twice on "
                "the same serial number."
            )

    code = normalise_error_code(ticket.error_code)
    if code is None:
        flags.append(
            "NO ERROR CODE RECORDED: the empty or N/A value is not a fault "
            "code and must not be treated as an error by itself."
        )
    elif code in {"E-04", "E-11"} or "hot" in symptom or "overheat" in symptom:
        flags.append(
            "OVERHEATING GUIDANCE: switch off for 15 minutes and improve "
            "ventilation. Escalate if E-11 returns within one hour "
            "(FAQ-TS-212 page 4)."
        )

    if any(word in symptom for word in ("cracked", "drop", "fell", "fall", "physical damage")):
        flags.append(
            "WARRANTY CHECK: physical damage such as a cracked case is excluded "
            "from the standard warranty (WAR-POL-211 page 2, section 2.1)."
        )

    if ticket.status in {"Open", "In progress"}:
        flags.append(f"ACTIVE TICKET: status is {ticket.status}.")

    return flags


def format_ticket(ticket: Ticket) -> str:
    """Format one ticket as readable text for a tool result."""
    code = normalise_error_code(ticket.error_code)
    lines = [
        f"Ticket: {ticket.ticket_id}",
        f"Product: {ticket.product or 'Not recorded'}",
        f"Serial number: {ticket.serial_number or 'Not recorded'}",
        f"Purchase date: {ticket.purchase_date or 'Not recorded'}",
        f"Error code: {code if code else 'Not recorded (N/A) - not a fault by itself'}",
        f"Symptom: {ticket.symptom or 'Not recorded'}",
        f"Status: {ticket.status or 'Not recorded'}",
        f"Resolution: {ticket.resolution or 'Not recorded'}",
        f"Closed date: {ticket.closed_date or 'Not closed'}",
    ]
    flags = ticket_flags(ticket)
    if flags:
        lines.append("Notices:")
        lines.extend(f"- {flag}" for flag in flags)
    return "\n".join(lines)


def active_ticket_ids(tickets: Iterable[Ticket] | None = None) -> list[str]:
    """Return IDs of all Open and In progress tickets."""
    rows = list(tickets) if tickets is not None else load_tickets()
    return [
        ticket.ticket_id
        for ticket in rows
        if ticket.status in {"Open", "In progress"}
    ]


def missing_error_code_ids(tickets: Iterable[Ticket] | None = None) -> list[str]:
    """Return IDs of rows without a usable error code (empty or N/A)."""
    rows = list(tickets) if tickets is not None else load_tickets()
    return [ticket.ticket_id for ticket in rows if not has_error_code(ticket)]


def dataset_summary() -> dict[str, object]:
    """Return a compact, data-derived summary used by the UI and tests."""
    tickets = load_tickets()
    safety = [ticket.ticket_id for ticket in tickets if is_safety_ticket(ticket)]
    return {
        "total": len(tickets),
        "status_counts": status_counts(tickets),
        "active_ids": active_ticket_ids(tickets),
        "missing_error_code_ids": missing_error_code_ids(tickets),
        "safety_ids": safety,
    }
