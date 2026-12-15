"""CLI: a buildings CSV, a works CSV, a funds CSV and a
studies config in, one logbook and one sale attestation per
building out.

    python -m condo_logbook buildings.csv works.csv funds.csv --studies studies.csv --out ./out
    python -m condo_logbook buildings.csv works.csv funds.csv --studies studies.json --out ./out --today 2026-12-13

--studies accepts a CSV or a JSON config (see README) and
may be omitted, in which case every building's study status
reads unknown. --today fixes the date the study countdowns
and fund positions are measured against (default: the real
current date). Works or fund rows naming a building_id with
no buildings entry are orphans: they belong to no logbook,
and the run names their count rather than dropping them
quietly. Local only: nothing is sent anywhere.
"""

from __future__ import annotations

import argparse
import sys
from datetime import date
from pathlib import Path

from .analyze import analyze_building
from .model import (load_buildings, load_funds, load_studies,
                    load_works)
from .report import write_outputs


def _clock_summary(report) -> str:
    clock = report.clock
    if clock.status == "unknown":
        return "study unknown"
    if clock.status == "overdue":
        return f"study OVERDUE by {clock.days_overdue} day(s)"
    if clock.status == "due_soon":
        return (f"study due in {clock.days_to_due} day(s) "
                f"(inside {clock.band})")
    return f"study due in {clock.days_to_due} day(s)"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="condo_logbook")
    ap.add_argument("buildings_csv",
                    help="CSV of buildings (see README)")
    ap.add_argument("works_csv", help="CSV of works")
    ap.add_argument("funds_csv", help="CSV of fund records")
    ap.add_argument("--studies", default=None,
                    help="studies config, CSV or JSON "
                         "(default: no studies on file)")
    ap.add_argument("--out", default="condo-logbook-out",
                    help="output directory for logbooks and "
                         "attestations")
    ap.add_argument("--today", default=None,
                    help="measurement date YYYY-MM-DD "
                         "(default: today)")
    args = ap.parse_args(argv)

    if args.today:
        try:
            today = date.fromisoformat(args.today)
        except ValueError:
            print(f"invalid --today date: {args.today}",
                  file=sys.stderr)
            return 2
    else:
        today = date.today()

    try:
        buildings = load_buildings(Path(args.buildings_csv))
        works = load_works(Path(args.works_csv))
        funds = load_funds(Path(args.funds_csv))
    except (OSError, ValueError) as exc:
        print(f"cannot read input: {exc}", file=sys.stderr)
        return 2
    if not buildings:
        print("no buildings in input", file=sys.stderr)
        return 2

    studies = {}
    if args.studies:
        try:
            studies = load_studies(Path(args.studies))
        except (OSError, ValueError) as exc:
            print(f"cannot read studies: {exc}",
                  file=sys.stderr)
            return 2

    known = {b.building_id for b in buildings}
    orphan_works = sum(1 for w in works
                       if w.building_id not in known)
    orphan_funds = sum(1 for f in funds
                        if f.building_id not in known)

    out_dir = Path(args.out)
    for building in sorted(buildings,
                           key=lambda b: b.building_id):
        report = analyze_building(
            building, works, funds,
            studies.get(building.building_id), today)
        write_outputs(report, out_dir, today)
        reserve = report.fund_position("reserve")
        reserve_text = ("no reserve records" if not
                        reserve.has_records else
                        f"reserve ${reserve.balance:,.2f}")
        print(f"{building.syndicate_name}: "
              f"{len(report.logbook_works())} work(s) on the "
              f"logbook (${report.logbook_total():,.2f}), "
              f"{reserve_text}, {_clock_summary(report)} "
              f"-> {out_dir}")
    if orphan_works or orphan_funds:
        print(f"orphan records named, in no logbook: "
              f"{orphan_works} work(s), {orphan_funds} fund "
              f"record(s) with a building_id not in the "
              f"buildings file")
    return 0
