"""Register engine: building, work, fund and study records
in, logbook, study clock, fund positions, contribution
tracking and attestation findings out.

Logbook: the statutory logbook is the building's recognised
works, dated and in date order, generated from the register
rather than reconstructed. A work whose category is outside
the documented four is held out and named, never logged. A
work with no cost on file is logged and counted, and
excluded from every dollar total, with the count of
unknown-cost works reported so the gap stays visible.

Study clock: the next study falls due on the last study
date plus the cycle years from the building's config. The
countdown is staged in three bands, 90, 30 and 7 days, one
band per building, the tightest band it has entered. A due
date already past is overdue and is named with the number
of days. A building with no study date on file, or a study
date with no cycle on file, reads study status unknown: the
register never guesses a date the config does not carry.

Fund position: per building and per fund, contributions
minus expenditures over the records on file, in dollars,
proven at the register date. A fund with no records reads
no records and its balance stays None: zero activity is
never presented as proof of a position. A record with no
amount is counted and named, and excluded from the totals.

Contribution tracking: the reserve-fund study implies a
contribution schedule, one levy per year of the cycle. The
tracking counts the reserve contributions dated inside the
current study period (from the last study date to the
register date) against the levies the clock says should
have landed by now: the full years elapsed in the period,
capped at the cycle length. Fewer levies on file than the
clock expects is a shortfall and is flagged with both
numbers. With no study on file the tracking reads unknown,
like the clock.

Attestation: assembled per building from the register
alone: fund balances, planned major work, special
contributions voted, litigation and arrears position, and
logbook currency (the most recent work on the logbook and
the count behind it). Every section states its source
position plainly: a section the register cannot prove is
named as a gap in the attestation itself, never filled in.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

from .model import (Building, FundRecord, PlannedWork,
                    StudyConfig, Work)

STUDY_BANDS = (7, 30, 90)  # days, tightest first
FUND_TYPES = ("reserve", "contingency")


def add_years(day: date, years: int) -> date:
    """The same calendar date a whole number of years later;
    a 29 February anchor lands on 28 February in a year
    without one."""
    try:
        return day.replace(year=day.year + years)
    except ValueError:
        return day.replace(year=day.year + years, day=28)


def study_band(days_to_due: int) -> int | None:
    """The tightest countdown band a number of days falls in,
    or None when the due date is further out than 90 days or
    already past (a past due date is overdue, named by the
    clock, not a countdown)."""
    if days_to_due < 0:
        return None
    for band in STUDY_BANDS:
        if days_to_due <= band:
            return band
    return None


@dataclass
class StudyClock:
    status: str  # unknown / overdue / due_soon / on_schedule
    last_study_date: date | None
    cycle_years: int | None
    next_due_date: date | None
    days_to_due: int | None  # negative when overdue
    band: int | None  # one of STUDY_BANDS when due_soon

    @property
    def days_overdue(self) -> int | None:
        if self.status == "overdue" and self.days_to_due is not None:
            return -self.days_to_due
        return None


@dataclass
class FundPosition:
    fund_type: str
    records: int  # recognised records on file
    unknown_amounts: int  # records carrying no amount
    contributions: float
    expenditures: float
    balance: float | None  # None when nothing proves a position

    @property
    def has_records(self) -> bool:
        return self.records > 0


@dataclass
class ContributionTracking:
    status: str  # unknown / tracked
    levies_on_file: int
    levies_total: float
    levies_expected: int | None
    shortfall: int  # expected minus on file, never below zero


@dataclass
class BuildingReport:
    building: Building
    works: list[Work]
    funds: list[FundRecord]
    study: StudyConfig | None
    today: date
    clock: StudyClock = field(init=False)
    tracking: ContributionTracking = field(init=False)

    def __post_init__(self) -> None:
        self.clock = self._study_clock()
        self.tracking = self._contribution_tracking()

    # -- logbook ------------------------------------------------

    def logbook_works(self) -> list[Work]:
        """Recognised works in date order; a work with no
        date on file sorts last and the logbook says so."""
        rows = [w for w in self.works if w.category_recognised]
        return sorted(rows, key=lambda w: (
            w.work_date is None, w.work_date or date.min,
            w.work_id))

    def unrecognised_works(self) -> list[Work]:
        return [w for w in self.works
                if not w.category_recognised]

    def unrecognised_funds(self) -> list[FundRecord]:
        return [f for f in self.funds if not f.recognised]

    def logbook_total(self) -> float:
        return round(sum(w.cost for w in self.logbook_works()
                         if w.cost is not None), 2)

    def logbook_unknown_costs(self) -> int:
        return sum(1 for w in self.logbook_works()
                   if w.cost is None)

    def totals_by_category(self) -> list[tuple[str, int, float, int]]:
        """Per category: (category, work count, cost total,
        works with no cost on file), in a fixed order."""
        result = []
        for category in ("maintenance", "inspection", "repair",
                         "major"):
            rows = [w for w in self.logbook_works()
                    if w.category == category]
            total = round(sum(w.cost for w in rows
                              if w.cost is not None), 2)
            unknown = sum(1 for w in rows if w.cost is None)
            result.append((category, len(rows), total, unknown))
        return result

    def last_work_date(self) -> date | None:
        dated = [w.work_date for w in self.logbook_works()
                 if w.work_date is not None]
        return max(dated) if dated else None

    # -- study clock ---------------------------------------------

    def _study_clock(self) -> StudyClock:
        study = self.study
        if study is None or study.last_study_date is None \
                or study.study_cycle_years is None:
            last = study.last_study_date if study else None
            cycle = study.study_cycle_years if study else None
            return StudyClock(status="unknown",
                              last_study_date=last,
                              cycle_years=cycle,
                              next_due_date=None,
                              days_to_due=None, band=None)
        due = add_years(study.last_study_date,
                        study.study_cycle_years)
        days = (due - self.today).days
        if days < 0:
            status, band = "overdue", None
        else:
            band = study_band(days)
            status = "due_soon" if band is not None \
                else "on_schedule"
        return StudyClock(status=status,
                          last_study_date=study.last_study_date,
                          cycle_years=study.study_cycle_years,
                          next_due_date=due, days_to_due=days,
                          band=band)

    # -- funds -----------------------------------------------------

    def fund_position(self, fund_type: str) -> FundPosition:
        rows = [f for f in self.funds if f.recognised
                and f.fund_type == fund_type]
        known = [f for f in rows if f.amount is not None]
        contributions = round(sum(
            f.amount for f in known
            if f.kind == "contribution"), 2)
        expenditures = round(sum(
            f.amount for f in known
            if f.kind == "expenditure"), 2)
        balance = round(contributions - expenditures, 2) \
            if known else None
        return FundPosition(
            fund_type=fund_type, records=len(rows),
            unknown_amounts=len(rows) - len(known),
            contributions=contributions,
            expenditures=expenditures, balance=balance)

    def fund_positions(self) -> list[FundPosition]:
        return [self.fund_position(t) for t in FUND_TYPES]

    # -- contribution tracking --------------------------------------

    def _contribution_tracking(self) -> ContributionTracking:
        clock = self.clock
        if clock.status == "unknown" \
                or clock.last_study_date is None \
                or clock.cycle_years is None:
            return ContributionTracking(
                status="unknown", levies_on_file=0,
                levies_total=0.00, levies_expected=None,
                shortfall=0)
        levies = [f for f in self.funds if f.recognised
                  and f.fund_type == "reserve"
                  and f.kind == "contribution"
                  and f.record_date is not None
                  and clock.last_study_date <= f.record_date
                  <= self.today]
        elapsed = 0
        while add_years(clock.last_study_date, elapsed + 1) \
                <= self.today:
            elapsed += 1
        expected = min(elapsed, clock.cycle_years)
        total = round(sum(f.amount for f in levies
                          if f.amount is not None), 2)
        return ContributionTracking(
            status="tracked", levies_on_file=len(levies),
            levies_total=total, levies_expected=expected,
            shortfall=max(0, expected - len(levies)))

    # -- attestation --------------------------------------------------

    def planned_works(self) -> list[PlannedWork]:
        return list(self.study.planned_works) if self.study \
            else []

    def attestation_gaps(self) -> list[str]:
        """The sections the register cannot prove for this
        building, named in plain words. A position stated as
        none on file (no litigation, no special contribution
        voted) is a position, not a gap."""
        gaps = []
        if self.clock.status == "unknown":
            gaps.append("study status unknown: no study date "
                        "and cycle on file")
        for position in self.fund_positions():
            if not position.has_records:
                gaps.append(f"{position.fund_type} fund: no "
                            f"records on file, no position "
                            f"proven")
            elif position.balance is None:
                gaps.append(f"{position.fund_type} fund: "
                            f"records on file carry no "
                            f"amounts, no position proven")
        if not self.study or self.study.arrears_total is None:
            gaps.append("arrears: not on file")
        if not self.logbook_works():
            gaps.append("logbook: no works on the register")
        return gaps

    def is_current(self) -> bool:
        """A fully current book: study clock on schedule and
        no overdue flag anywhere in the report."""
        return self.clock.status in ("on_schedule", "due_soon")


def analyze_building(building: Building, works: list[Work],
                     funds: list[FundRecord],
                     study: StudyConfig | None,
                     today: date) -> BuildingReport:
    return BuildingReport(
        building=building,
        works=[w for w in works
               if w.building_id == building.building_id],
        funds=[f for f in funds
               if f.building_id == building.building_id],
        study=study, today=today)
