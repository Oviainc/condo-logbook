"""Book records and study configs: CSV rows in, typed
objects out. Pure stdlib.

One run reads four inputs. Rows in the works and funds
files are grouped by building_id, so one set of files can
carry a whole manager book.

Buildings CSV columns (header row required):

    building_id, syndicate_name, units, manager

    building_id     the building's own key, as written
    syndicate_name  the syndicate's legal name, as written
    units           number of units; may be blank
    manager         the management firm or board contact,
                    as written; may be blank

Works CSV columns (header row required):

    work_id, building_id, date, category, description,
    cost, contractor, invoice_ref, warranty_expiry

    category        maintenance / inspection / repair /
                    major (see the category rule below)
    date            YYYY-MM-DD the work was done; may be
                    blank, and the logbook says so
    cost            the invoiced cost; may be blank
    warranty_expiry YYYY-MM-DD or blank

Funds CSV columns (header row required):

    building_id, fund_type, date, kind, amount

    fund_type       reserve / contingency
    kind            contribution / expenditure
    amount          dollars moved; may be blank

Studies config, CSV or JSON, one entry per building:

    building_id, last_study_date, study_cycle_years,
    planned_works, special_contributions, litigation_note,
    arrears_total

    last_study_date     YYYY-MM-DD the last reserve-fund
                        study was obtained; blank when the
                        building has none on file
    study_cycle_years   the study cycle in years from the
                        config, as given; may be blank
    planned_works       the study's planned major works:
                        entries separated by ";", each entry
                        "description | expected year |
                        estimated cost", year and cost each
                        optional per entry
    special_contributions   special contributions voted, as
                        written in the source; kept as text,
                        never parsed into dollars
    litigation_note     litigation position, as written;
                        blank reads as none on file
    arrears_total       arrears on the book at config date;
                        may be blank

The JSON form accepts a list of objects with those keys, an
object with a "studies" list, or an object mapping each
building_id to its config object. In JSON, planned_works
may be a list of objects with description, expected_year
and estimated_cost keys, or a list of strings in the CSV
entry form above.

Category rule (deterministic, documented, never guessed): a
work whose category is outside the four documented values
is held out of the logbook and out of every total, and the
register names it as unrecognised, so a typo in the source
can never silently become a maintenance act. The same rule
applies to a fund record whose fund_type or kind is outside
the documented values: held out of every fund total and
named.

No-invention rule, same discipline as the seat sentinel,
the AP sentinel and the bond register: a field the input
leaves blank stays None on the record. Analysis never fills
a gap with an assumed value: a building with no study date
on file reads study status unknown, never a guessed date,
and a building with no fund records reads no records,
never zero activity presented as proof.
"""

from __future__ import annotations

import csv
import json
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

BUILDING_COLUMNS = ["building_id", "syndicate_name", "units",
                    "manager"]

WORK_COLUMNS = ["work_id", "building_id", "date", "category",
                "description", "cost", "contractor",
                "invoice_ref", "warranty_expiry"]

FUND_COLUMNS = ["building_id", "fund_type", "date", "kind",
                "amount"]

STUDY_COLUMNS = ["building_id", "last_study_date",
                 "study_cycle_years", "planned_works",
                 "special_contributions", "litigation_note",
                 "arrears_total"]

WORK_CATEGORIES = {"maintenance", "inspection", "repair",
                   "major"}
FUND_TYPES = {"reserve", "contingency"}
FUND_KINDS = {"contribution", "expenditure"}


def _clean(value) -> str:
    return ("" if value is None else str(value)).strip()


def _money_or_none(value) -> float | None:
    raw = _clean(value).replace("$", "").replace(",", "")
    if not raw:
        return None
    try:
        return round(float(raw), 2)
    except ValueError:
        return None


def _int_or_none(value) -> int | None:
    raw = _clean(value)
    if not raw:
        return None
    try:
        return int(raw)
    except ValueError:
        return None


def _date_or_none(value) -> date | None:
    raw = _clean(value)
    if not raw:
        return None
    try:
        return date.fromisoformat(raw)
    except ValueError:
        return None


@dataclass
class Building:
    building_id: str
    syndicate_name: str
    source_row: int  # 1-based data row in the source file
    units: int | None = None
    manager: str = ""


@dataclass
class Work:
    work_id: str
    building_id: str
    source_row: int
    work_date: date | None = None
    category: str = ""  # normalised lower-case
    description: str = ""
    cost: float | None = None
    contractor: str = ""
    invoice_ref: str = ""
    warranty_expiry: date | None = None

    @property
    def category_recognised(self) -> bool:
        return self.category in WORK_CATEGORIES


@dataclass
class FundRecord:
    building_id: str
    source_row: int
    fund_type: str = ""  # normalised lower-case
    record_date: date | None = None
    kind: str = ""  # normalised lower-case
    amount: float | None = None

    @property
    def recognised(self) -> bool:
        return self.fund_type in FUND_TYPES \
            and self.kind in FUND_KINDS


@dataclass
class PlannedWork:
    description: str
    expected_year: int | None = None
    estimated_cost: float | None = None


@dataclass
class StudyConfig:
    building_id: str
    last_study_date: date | None = None
    study_cycle_years: int | None = None
    planned_works: list[PlannedWork] = field(
        default_factory=list)
    special_contributions: str = ""  # as written, never parsed
    litigation_note: str = ""  # as written; blank = none on file
    arrears_total: float | None = None


def building_from_row(row: dict, source_row: int) -> Building:
    return Building(
        building_id=_clean(row.get("building_id")),
        syndicate_name=_clean(row.get("syndicate_name")),
        source_row=source_row,
        units=_int_or_none(row.get("units")),
        manager=_clean(row.get("manager")),
    )


def work_from_row(row: dict, source_row: int) -> Work:
    return Work(
        work_id=_clean(row.get("work_id")),
        building_id=_clean(row.get("building_id")),
        source_row=source_row,
        work_date=_date_or_none(row.get("date")),
        category=_clean(row.get("category")).lower(),
        description=_clean(row.get("description")),
        cost=_money_or_none(row.get("cost")),
        contractor=_clean(row.get("contractor")),
        invoice_ref=_clean(row.get("invoice_ref")),
        warranty_expiry=_date_or_none(row.get("warranty_expiry")),
    )


def fund_from_row(row: dict, source_row: int) -> FundRecord:
    return FundRecord(
        building_id=_clean(row.get("building_id")),
        source_row=source_row,
        fund_type=_clean(row.get("fund_type")).lower(),
        record_date=_date_or_none(row.get("date")),
        kind=_clean(row.get("kind")).lower(),
        amount=_money_or_none(row.get("amount")),
    )


def _planned_from_text(entry: str) -> PlannedWork | None:
    parts = [part.strip() for part in entry.split("|")]
    if not parts or not parts[0]:
        return None
    return PlannedWork(
        description=parts[0],
        expected_year=_int_or_none(parts[1])
        if len(parts) > 1 else None,
        estimated_cost=_money_or_none(parts[2])
        if len(parts) > 2 else None,
    )


def _planned_from_value(value) -> list[PlannedWork]:
    """Planned works from a CSV cell or a JSON value, in the
    forms documented at the top of this module."""
    if value is None:
        return []
    if isinstance(value, str):
        entries = value.split(";")
    elif isinstance(value, list):
        entries = value
    else:
        return []
    planned: list[PlannedWork] = []
    for entry in entries:
        if isinstance(entry, dict):
            item = PlannedWork(
                description=_clean(entry.get("description")),
                expected_year=_int_or_none(
                    entry.get("expected_year")),
                estimated_cost=_money_or_none(
                    entry.get("estimated_cost")),
            )
            if item.description:
                planned.append(item)
        else:
            item = _planned_from_text(_clean(entry))
            if item is not None:
                planned.append(item)
    return planned


def _study_from_entry(building_id: str, entry: dict) -> StudyConfig:
    return StudyConfig(
        building_id=_clean(building_id),
        last_study_date=_date_or_none(
            entry.get("last_study_date")),
        study_cycle_years=_int_or_none(
            entry.get("study_cycle_years")),
        planned_works=_planned_from_value(
            entry.get("planned_works")),
        special_contributions=_clean(
            entry.get("special_contributions")),
        litigation_note=_clean(entry.get("litigation_note")),
        arrears_total=_money_or_none(entry.get("arrears_total")),
    )


def _load_csv(path: Path, required: list[str],
              label: str) -> list[dict]:
    with open(path, newline="", encoding="utf-8-sig") as fh:
        reader = csv.DictReader(fh)
        missing = [c for c in required
                   if c not in (reader.fieldnames or [])]
        if missing:
            raise ValueError(
                f"{path.name}: missing required column(s): "
                f"{', '.join(missing)}")
        return [row for row in reader if any(row.values())]


def load_buildings(path: Path) -> list[Building]:
    rows = _load_csv(path, BUILDING_COLUMNS, "buildings")
    return [building_from_row(row, i + 1)
            for i, row in enumerate(rows)]


def load_works(path: Path) -> list[Work]:
    rows = _load_csv(path, WORK_COLUMNS, "works")
    return [work_from_row(row, i + 1)
            for i, row in enumerate(rows)]


def load_funds(path: Path) -> list[FundRecord]:
    rows = _load_csv(path, FUND_COLUMNS, "funds")
    return [fund_from_row(row, i + 1)
            for i, row in enumerate(rows)]


def load_studies(path: Path) -> dict[str, StudyConfig]:
    """Read a studies config, CSV or JSON, keyed by
    building_id exactly as written in the buildings file."""
    if path.suffix.lower() == ".json":
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        entries: dict[str, dict] = {}
        if isinstance(data, dict) and "studies" in data:
            data = data["studies"]
        if isinstance(data, list):
            for entry in data:
                entries[_clean(entry.get("building_id"))] = entry
        elif isinstance(data, dict):
            entries = dict(data)
        else:
            raise ValueError(f"{path.name}: unrecognised "
                             f"studies JSON")
        return {key: _study_from_entry(key, entry)
                for key, entry in entries.items() if key}
    rows = _load_csv(path, STUDY_COLUMNS, "studies")
    studies: dict[str, StudyConfig] = {}
    for row in rows:
        entry = _study_from_entry(row.get("building_id"), row)
        if entry.building_id:
            studies[entry.building_id] = entry
    return studies
