"""Outputs: the dated logbook (Markdown + JSON) and the
sale attestation (Markdown) for one building.

Every number in these files comes from the input files or
the arithmetic in analyze.py. A value the input does not
contain is rendered as unknown or as no records, never
filled in. The dollar figures are the syndicate's own work
costs and fund movements, never a price. The attestation is
assembled by the register and signed by a manager alone:
nothing in it is sent anywhere, and the documents state on
their face that board, voting and spending decisions stay
with the syndicate.
"""

from __future__ import annotations

import json
import re
import unicodedata
from datetime import date
from pathlib import Path

from .analyze import BuildingReport, FundPosition
from .model import Work


def slugify(name: str) -> str:
    decomposed = unicodedata.normalize("NFKD", name)
    plain = "".join(ch for ch in decomposed
                    if not unicodedata.combining(ch))
    slug = re.sub(r"[^a-z0-9]+", "-", plain.lower()).strip("-")
    return slug or "building"


def _money(value: float | None) -> str:
    if value is None:
        return "unknown"
    if value < 0:
        return f"-${abs(value):,.2f}"
    return f"${value:,.2f}"


def _clock_text(report: BuildingReport) -> str:
    clock = report.clock
    if clock.status == "unknown":
        return ("unknown: no study date and cycle on file, "
                "and the register never guesses a date")
    base = (f"last study {clock.last_study_date.isoformat()}, "
            f"cycle {clock.cycle_years} year(s), next due "
            f"{clock.next_due_date.isoformat()}")
    if clock.status == "overdue":
        return (f"{base} · OVERDUE by "
                f"{clock.days_overdue} day(s)")
    if clock.status == "due_soon":
        return (f"{base} · {clock.days_to_due} day(s) left · "
                f"inside {clock.band} days")
    return f"{base} · {clock.days_to_due} day(s) left"


def _fund_dict(position: FundPosition) -> dict:
    return {
        "fund_type": position.fund_type,
        "records_on_file": position.records,
        "records_unknown_amount": position.unknown_amounts,
        "contributions": position.contributions
        if position.has_records else None,
        "expenditures": position.expenditures
        if position.has_records else None,
        "balance": position.balance,
    }


def _work_dict(work: Work) -> dict:
    return {
        "source_row": work.source_row,
        "work_id": work.work_id,
        "building_id": work.building_id,
        "date": work.work_date.isoformat()
        if work.work_date else None,
        "category": work.category,
        "description": work.description,
        "cost": work.cost,
        "contractor": work.contractor,
        "invoice_ref": work.invoice_ref,
        "warranty_expiry": work.warranty_expiry.isoformat()
        if work.warranty_expiry else None,
    }


def _work_line(work: Work) -> str:
    when = work.work_date.isoformat() if work.work_date \
        else "no date on file"
    warranty = (f" · warranty to "
                f"{work.warranty_expiry.isoformat()}"
                if work.warranty_expiry else "")
    return (f"{when} · {work.category} · "
            f"{work.description or 'no description'} · "
            f"{_money(work.cost)} · "
            f"{work.contractor or 'no contractor'} · "
            f"invoice {work.invoice_ref or 'not on file'}"
            f"{warranty}")


def _tracking_dict(report: BuildingReport) -> dict:
    tracking = report.tracking
    return {
        "status": tracking.status,
        "reserve_levies_in_period": tracking.levies_on_file,
        "reserve_levies_total": tracking.levies_total,
        "levies_expected_by_clock": tracking.levies_expected,
        "shortfall": tracking.shortfall,
    }


def attestation_dict(report: BuildingReport,
                     run_date: date) -> dict:
    study = report.study
    last_work = report.last_work_date()
    return {
        "building_id": report.building.building_id,
        "syndicate_name": report.building.syndicate_name,
        "units": report.building.units,
        "manager": report.building.manager or None,
        "attestation_date": run_date.isoformat(),
        "funds": [_fund_dict(p)
                  for p in report.fund_positions()],
        "planned_major_works": [
            {"description": p.description,
             "expected_year": p.expected_year,
             "estimated_cost": p.estimated_cost}
            for p in report.planned_works()
        ],
        "special_contributions_voted":
            study.special_contributions if study else "",
        "litigation":
            study.litigation_note if study else "",
        "arrears_total":
            study.arrears_total if study else None,
        "logbook_currency": {
            "works_on_logbook": len(report.logbook_works()),
            "last_work_date": last_work.isoformat()
            if last_work else None,
        },
        "study_status": {
            "status": report.clock.status,
            "last_study_date":
                report.clock.last_study_date.isoformat()
                if report.clock.last_study_date else None,
            "cycle_years": report.clock.cycle_years,
            "next_due_date":
                report.clock.next_due_date.isoformat()
                if report.clock.next_due_date else None,
            "days_to_due": report.clock.days_to_due,
            "days_overdue": report.clock.days_overdue,
            "band": report.clock.band,
        },
        "gaps": report.attestation_gaps(),
    }


def logbook_dict(report: BuildingReport, run_date: date) -> dict:
    return {
        "building_id": report.building.building_id,
        "syndicate_name": report.building.syndicate_name,
        "units": report.building.units,
        "manager": report.building.manager or None,
        "register_date": run_date.isoformat(),
        "logbook": [_work_dict(w)
                    for w in report.logbook_works()],
        "logbook_works": len(report.logbook_works()),
        "logbook_total": report.logbook_total(),
        "logbook_unknown_costs": report.logbook_unknown_costs(),
        "totals_by_category": [
            {"category": category, "works": count,
             "cost": total, "works_unknown_cost": unknown}
            for category, count, total, unknown
            in report.totals_by_category()
        ],
        "study_clock": attestation_dict(report, run_date)
        ["study_status"],
        "contribution_tracking": _tracking_dict(report),
        "funds": [_fund_dict(p)
                  for p in report.fund_positions()],
        "unrecognised_works": [
            _work_dict(w) for w in report.unrecognised_works()
        ],
        "unrecognised_fund_records": len(
            report.unrecognised_funds()),
        "attestation": attestation_dict(report, run_date),
    }


def _fund_lines(report: BuildingReport) -> list[str]:
    lines = []
    for position in report.fund_positions():
        if not position.has_records:
            lines.append(f"- {position.fund_type} fund: no "
                         f"records on file. No position is "
                         f"proven for this fund.")
            continue
        lines.append(
            f"- {position.fund_type} fund: "
            f"{position.records} record(s) · contributions "
            f"{_money(position.contributions)} · expenditures "
            f"{_money(position.expenditures)} · balance "
            f"**{_money(position.balance)}**")
        if position.unknown_amounts:
            lines.append(
                f"  - {position.unknown_amounts} record(s) "
                f"carry no amount and are excluded from "
                f"these totals.")
    return lines


def _tracking_lines(report: BuildingReport) -> list[str]:
    tracking = report.tracking
    if tracking.status == "unknown":
        return ["- Contribution tracking: unknown, because "
                "the study clock is unknown. Levies are "
                "counted only against a study on file."]
    lines = [
        f"- Reserve levies inside the current study period: "
        f"{tracking.levies_on_file} on file, totalling "
        f"{_money(tracking.levies_total)} · the clock "
        f"expects {tracking.levies_expected} by this date"]
    if tracking.shortfall:
        lines.append(f"- SHORTFALL: {tracking.shortfall} "
                     f"levy(ies) fewer than the study clock "
                     f"expects.")
    return lines


def logbook_markdown(report: BuildingReport,
                     run_date: date) -> str:
    building = report.building
    units = building.units if building.units is not None \
        else "unknown"
    lines = [
        f"# Maintenance logbook: {building.syndicate_name}",
        f"Dated: {run_date.isoformat()} · Building "
        f"{building.building_id} · Units: {units} · Manager: "
        f"{building.manager or 'not on file'}",
        "",
        "Generated from the works register. Every entry "
        "below was entered once, with its invoice, "
        "contractor and warranty as given in the input.",
        "",
        "## Logbook",
    ]
    if not report.logbook_works():
        lines.append("- No works on the register for this "
                     "building.")
    for work in report.logbook_works():
        lines.append(f"- {_work_line(work)}")
    lines.append(f"- Total cost of works on the logbook: "
                 f"**{_money(report.logbook_total())}**")
    if report.logbook_unknown_costs():
        lines.append(
            f"- {report.logbook_unknown_costs()} work(s) "
            f"carry no cost in the input and are excluded "
            f"from the total.")
    lines += ["", "## Works by category"]
    for category, count, total, unknown \
            in report.totals_by_category():
        suffix = (f" · {unknown} with no cost on file"
                  if unknown else "")
        lines.append(f"- {category}: {count} work(s), "
                     f"{_money(total)}{suffix}")
    lines += ["", "## Reserve-fund study clock",
              f"- {_clock_text(report)}"]
    lines += _tracking_lines(report)
    lines += ["", "## Fund positions at the register date"]
    lines += _fund_lines(report)
    if report.unrecognised_works() \
            or report.unrecognised_funds():
        lines += ["", "## Records not recognised"]
        lines.append("These records carry a category, fund "
                     "type or kind outside the documented "
                     "lists. They are held out of the logbook "
                     "and every total until the source is "
                     "corrected:")
        for work in report.unrecognised_works():
            lines.append(f"- work {work.work_id or 'no id'} · "
                         f"category "
                         f"\"{work.category or 'blank'}\" · "
                         f"{work.description or 'no description'}")
        if report.unrecognised_funds():
            lines.append(f"- {len(report.unrecognised_funds())} "
                         f"fund record(s) with an "
                         f"unrecognised fund type or kind")
    lines += ["",
              "Register rule: the logbook is generated from "
              "the register, never reconstructed by hand. "
              "Amounts are the syndicate's own figures as "
              "given in the input; nothing here is estimated. "
              "Board, voting and every spending decision "
              "stay with the syndicate's directors, never "
              "with the register."]
    return "\n".join(lines) + "\n"


def attestation_markdown(report: BuildingReport,
                         run_date: date) -> str:
    building = report.building
    study = report.study
    data = attestation_dict(report, run_date)
    units = building.units if building.units is not None \
        else "unknown"
    lines = [
        f"# Sale attestation (assembled from the register): "
        f"{building.syndicate_name}",
        f"Dated: {run_date.isoformat()} · Building "
        f"{building.building_id} · Units: {units}",
        "",
        "Assembled from the building's register at the date "
        "above. A manager alone signs this attestation; the "
        "register assembles it and signs nothing.",
        "",
        "## Fund balances",
    ]
    lines += _fund_lines(report)
    lines += ["", "## Planned major work"]
    planned = report.planned_works()
    if not planned:
        lines.append("- None on file: the study config "
                     "carries no planned major works.")
    for item in planned:
        year = item.expected_year if item.expected_year \
            is not None else "year not on file"
        lines.append(f"- {item.description} · expected "
                     f"{year} · estimated "
                     f"{_money(item.estimated_cost)}")
    lines += ["", "## Special contributions voted",
              f"- {study.special_contributions if study and study.special_contributions else 'None voted on file.'}",
              "", "## Litigation",
              f"- {study.litigation_note if study and study.litigation_note else 'None on file.'}",
              "", "## Arrears",
              f"- Arrears on the book: "
              f"**{_money(data['arrears_total'])}**",
              "", "## Logbook currency",
              f"- Works on the logbook: "
              f"{data['logbook_currency']['works_on_logbook']} "
              f"· most recent work: "
              f"{data['logbook_currency']['last_work_date'] or 'none on file'}",
              "", "## Reserve-fund study",
              f"- {_clock_text(report)}"]
    gaps = data["gaps"]
    lines += ["", "## Gaps named"]
    if not gaps:
        lines.append("- None: every section above is proven "
                     "from the register.")
    for gap in gaps:
        lines.append(f"- GAP: {gap}")
    lines += ["",
              "This attestation reports the register as it "
              "stands at its date. It is not a legal opinion, "
              "and board, voting and spending decisions stay "
              "with the syndicate's directors."]
    return "\n".join(lines) + "\n"


def write_outputs(report: BuildingReport, out_dir: Path,
                  run_date: date) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    slug = slugify(report.building.syndicate_name)
    stamp = run_date.isoformat()
    paths = []
    md = out_dir / f"logbook-{slug}-{stamp}.md"
    md.write_text(logbook_markdown(report, run_date),
                  encoding="utf-8")
    paths.append(md)
    js = out_dir / f"logbook-{slug}-{stamp}.json"
    js.write_text(json.dumps(logbook_dict(report, run_date),
                             indent=2, ensure_ascii=False),
                  encoding="utf-8")
    paths.append(js)
    att = out_dir / f"attestation-{slug}-{stamp}.md"
    att.write_text(attestation_markdown(report, run_date),
                   encoding="utf-8")
    paths.append(att)
    return paths
