# Condo Logbook: Carnet de Copropriété Tenu

![Condo Logbook](docs/banner.svg)

A condominium maintenance-logbook, reserve-fund study and
sale-attestation register for condo syndicates and their
managers (IDEA #51 in the OVIA income-ideas programme). A
syndicate's statutory memory, the maintenance logbook, the
periodic reserve-fund study and the attestation every unit
sale turns on, is kept today, where it is kept at all, in
binders, board-member inboxes and a manager's spreadsheet,
rebuilt by hand each time a buyer or a notary asks. The
register holds every work, fund movement and study fact in
one living record per building and produces the two
artifacts the work needs: a **dated logbook** per building
(works in date order with their invoices, contractors and
warranties, the study clock, fund positions proven at the
register date) and a **sale attestation** assembled from
that register in minutes (fund balances, planned major
work, special contributions voted, litigation and arrears
position, logbook currency), with every gap named in the
document itself.

Pure Python standard library. Local only: files in, files
out, nothing is sent anywhere and no manager platform is
called.

## What it computes

| Output | Rule |
|---|---|
| Logbook | The building's recognised works, dated, in date order, generated from the register; totals by category (maintenance, inspection, repair, major) |
| Study clock | Next study due on the last study date plus the cycle years from config; countdown banded at 90, 30 and 7 days, tightest band only; a past due date is overdue and named with its days |
| Study status unknown | No study date on file, or a date with no cycle: the register says unknown and never guesses a date |
| Fund position | Per fund (reserve, contingency): contributions minus expenditures over the records on file, proven at the register date |
| No records | A fund with no records reads no records and its balance stays unknown; zero activity is never presented as proof |
| Contribution tracking | Reserve levies dated inside the current study period, counted against the levies the clock expects by now (full years elapsed in the period, capped at the cycle length); a shortfall is flagged with both numbers |
| Sale attestation | Fund balances, planned major work, special contributions voted, litigation and arrears position, logbook currency, assembled per building as a dated document |
| Gaps named | Every attestation section the register cannot prove is listed under Gaps named in the attestation itself |

Discipline, documented in `condo_logbook/model.py`: a work
whose category is outside the four documented values, and a
fund record whose fund type or kind is outside the
documented values, are held out of the logbook and every
total and named as unrecognised, so a typo in the source
can never silently become a maintenance act or a fund
movement. Amounts and dates the input leaves blank stay
unknown: the record is registered and counted, excluded
from dollar totals, and the count of unknown-amount records
is printed so the gap stays visible. Special contributions
and litigation notes are carried as written and never
parsed or summarised by the register.

## Input format

Buildings CSV with a header row. Required columns:

```
building_id, syndicate_name, units, manager
```

Works CSV with a header row. Required columns:

```
work_id, building_id, date, category, description, cost,
contractor, invoice_ref, warranty_expiry
```

- `category`: `maintenance`, `inspection`, `repair` or
  `major`
- `date`, `warranty_expiry`: YYYY-MM-DD; blank where the
  source has none
- `cost`: the invoiced cost; blank where not on file

Funds CSV with a header row. Required columns:

```
building_id, fund_type, date, kind, amount
```

- `fund_type`: `reserve` or `contingency`
- `kind`: `contribution` or `expenditure`

Studies config, CSV or JSON, one entry per building:

```
building_id, last_study_date, study_cycle_years,
planned_works, special_contributions, litigation_note,
arrears_total
```

- `planned_works`: entries separated by `;`, each entry
  `description | expected year | estimated cost`, with
  year and cost optional per entry. In JSON, a list of
  objects with `description`, `expected_year` and
  `estimated_cost` keys, or a list of strings in the same
  entry form.
- The JSON form accepts a list of objects with the config
  keys, an object with a `studies` list, or an object
  mapping each building_id to its config.
- A building with no studies entry, or a blank study date,
  reads study status unknown.

Rows in the works and funds files are grouped by
building_id, so one set of files carries a whole manager
book. Rows naming a building_id with no buildings entry
are orphans: the run names their count and they enter no
logbook.

## Run

```
python -m condo_logbook samples/buildings-sample.csv samples/works-sample.csv samples/funds-sample.csv --studies samples/studies-sample.csv --out out --today 2026-12-13
python -m unittest discover -s tests -v
```

`--today` fixes the date the study countdowns and fund
positions are measured against (default: the real current
date). `--studies` may be omitted, in which case every
building's study status reads unknown. Per building, the
run writes `logbook-<syndicate>-<date>.md`,
`logbook-<syndicate>-<date>.json` and
`attestation-<syndicate>-<date>.md` into the output
directory, and prints one summary line per building.

The sample book is fictional throughout: three syndicates
built to exercise every rule (a fully current book, a book
whose study is overdue with a contribution shortfall behind
it, and a small self-managed building with no study and no
fund records on file, every gap named).

## Honest limits

- CSV input only. There are no manager-platform connectors,
  no accounting feeds and no automatic document reading in
  this version: the book arrives as exports or spreadsheets
  saved as CSV, and the study facts arrive as config.
- The register reads the book it is given. A work or a fund
  movement missing from the export is missing from the
  logbook; a wrong category or date in the source flows
  through, except that an unrecognised category, fund type
  or kind is held out and named rather than guessed.
- The register assembles the attestation and a manager
  alone signs it. The attestation reports the register as
  it stands at its date; it is not a legal opinion, and
  whether it satisfies a given sale is for the manager and
  the notary to judge.
- Fund positions prove one thing only: the arithmetic of
  the records on file at the register date. The register
  does not reconcile against bank statements, and a fund
  with no records on file is reported as exactly that,
  never as a proven zero.
- Contribution tracking counts levies against the study
  clock, one expected levy per year of the cycle. A study
  that implies a different schedule is a later layer; the
  tracking states its rule on its face.
- Board, voting and every spending decision stay with the
  syndicate's directors, never with the register. The
  register keeps the record, counts the days and assembles
  the paper, and takes no decision of its own.
- One set of files, one run, one register date. Continuous
  updating, per-manager views and platform connectors are
  later layers, named here so the boundary of this version
  is plain.
