import json
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from condo_logbook.analyze import (add_years, analyze_building,
                                   study_band)
from condo_logbook.model import (Building, FundRecord,
                                 StudyConfig, Work, load_buildings,
                                 load_funds, load_studies,
                                 load_works)
from condo_logbook.report import attestation_dict, logbook_dict

TODAY = date(2026, 12, 13)
SAMPLES = Path(__file__).resolve().parent.parent / "samples"

_row = [0]


def building(**overrides) -> Building:
    base = dict(building_id="B-1", syndicate_name="Syndicat",
                source_row=1, units=12, manager="Manager")
    base.update(overrides)
    return Building(**base)


def work(**overrides) -> Work:
    _row[0] += 1
    base = dict(work_id=f"W-{_row[0]}", building_id="B-1",
                source_row=_row[0], work_date=date(2026, 1, 10),
                category="maintenance", description="Work",
                cost=1000.00, contractor="Contractor",
                invoice_ref="INV-1", warranty_expiry=None)
    base.update(overrides)
    return Work(**base)


def fund(**overrides) -> FundRecord:
    _row[0] += 1
    base = dict(building_id="B-1", source_row=_row[0],
                fund_type="reserve",
                record_date=date(2026, 1, 10),
                kind="contribution", amount=5000.00)
    base.update(overrides)
    return FundRecord(**base)


def study(**overrides) -> StudyConfig:
    base = dict(building_id="B-1",
                last_study_date=date(2024, 6, 1),
                study_cycle_years=5, planned_works=[],
                special_contributions="", litigation_note="",
                arrears_total=0.00)
    base.update(overrides)
    return StudyConfig(**base)


def report_for(works=(), funds=(), cfg=None, bldg=None):
    return analyze_building(bldg or building(), list(works),
                            list(funds), cfg, TODAY)


# --- loading ------------------------------------------------------------------

class LoadingTests(unittest.TestCase):

    def _write(self, text: str, suffix: str = ".csv") -> Path:
        fh = tempfile.NamedTemporaryFile(
            "w", suffix=suffix, delete=False, encoding="utf-8")
        fh.write(text)
        fh.close()
        return Path(fh.name)

    def test_load_buildings_parses_types(self):
        path = self._write(
            "building_id,syndicate_name,units,manager\n"
            "B-1,Syndicat Test,24,Gestion Test\n")
        rows = load_buildings(path)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0].units, 24)
        self.assertEqual(rows[0].manager, "Gestion Test")

    def test_load_works_parses_types(self):
        path = self._write(
            "work_id,building_id,date,category,description,"
            "cost,contractor,invoice_ref,warranty_expiry\n"
            "W-1,B-1,2026-03-01,MAJOR,Roof,\"12,500\","
            "Toitures,INV-9,2031-03-01\n")
        rows = load_works(path)
        self.assertEqual(rows[0].cost, 12500.00)
        self.assertEqual(rows[0].category, "major")
        self.assertEqual(rows[0].work_date, date(2026, 3, 1))
        self.assertEqual(rows[0].warranty_expiry,
                         date(2031, 3, 1))

    def test_blank_fields_stay_none(self):
        path = self._write(
            "work_id,building_id,date,category,description,"
            "cost,contractor,invoice_ref,warranty_expiry\n"
            "W-2,B-1,,maintenance,Visit,,,, \n")
        rows = load_works(path)
        self.assertIsNone(rows[0].work_date)
        self.assertIsNone(rows[0].cost)
        self.assertIsNone(rows[0].warranty_expiry)
        path = self._write(
            "building_id,fund_type,date,kind,amount\n"
            "B-1,reserve,,contribution,\n")
        funds = load_funds(path)
        self.assertIsNone(funds[0].amount)
        self.assertIsNone(funds[0].record_date)

    def test_missing_column_raises(self):
        path = self._write("building_id,syndicate_name\nB-1,X\n")
        with self.assertRaises(ValueError):
            load_buildings(path)
        path = self._write("building_id,fund_type\nB-1,reserve\n")
        with self.assertRaises(ValueError):
            load_funds(path)

    def test_load_studies_csv_planned_works_parsing(self):
        path = self._write(
            "building_id,last_study_date,study_cycle_years,"
            "planned_works,special_contributions,"
            "litigation_note,arrears_total\n"
            "B-1,2023-04-15,5,Roof | 2029 | 240000; "
            "Elevator | 2031,Voted text,,1500\n")
        loaded = load_studies(path)
        cfg = loaded["B-1"]
        self.assertEqual(cfg.last_study_date, date(2023, 4, 15))
        self.assertEqual(cfg.study_cycle_years, 5)
        self.assertEqual(len(cfg.planned_works), 2)
        self.assertEqual(cfg.planned_works[0].estimated_cost,
                         240000.00)
        self.assertEqual(cfg.planned_works[1].expected_year, 2031)
        self.assertIsNone(cfg.planned_works[1].estimated_cost)
        self.assertEqual(cfg.special_contributions, "Voted text")
        self.assertEqual(cfg.arrears_total, 1500.00)

    def test_load_studies_json_forms(self):
        list_form = self._write(json.dumps({"studies": [
            {"building_id": "B-1",
             "last_study_date": "2023-04-15",
             "study_cycle_years": 5,
             "planned_works": [{"description": "Roof",
                                "expected_year": 2029,
                                "estimated_cost": 240000}],
             "arrears_total": 10}]}), suffix=".json")
        map_form = self._write(json.dumps(
            {"B-1": {"last_study_date": "2023-04-15",
                     "study_cycle_years": 5}}), suffix=".json")
        for path in (list_form, map_form):
            loaded = load_studies(path)
            self.assertEqual(loaded["B-1"].last_study_date,
                             date(2023, 4, 15))
            self.assertEqual(loaded["B-1"].study_cycle_years, 5)
        loaded = load_studies(list_form)
        self.assertEqual(
            loaded["B-1"].planned_works[0].description, "Roof")


# --- logbook generation -----------------------------------------------------------

class LogbookTests(unittest.TestCase):

    def test_logbook_in_date_order(self):
        rows = [work(work_date=date(2026, 5, 1)),
                work(work_date=date(2024, 2, 1)),
                work(work_date=date(2025, 8, 15))]
        report = report_for(works=rows)
        dates = [w.work_date for w in report.logbook_works()]
        self.assertEqual(dates, [date(2024, 2, 1),
                                 date(2025, 8, 15),
                                 date(2026, 5, 1)])

    def test_dateless_work_sorts_last_and_is_logged(self):
        rows = [work(work_date=None),
                work(work_date=date(2025, 1, 1))]
        report = report_for(works=rows)
        logged = report.logbook_works()
        self.assertEqual(len(logged), 2)
        self.assertIsNone(logged[-1].work_date)

    def test_totals_by_category(self):
        rows = [work(category="maintenance", cost=100.00),
                work(category="maintenance", cost=250.50),
                work(category="major", cost=9000.00),
                work(category="inspection", cost=None)]
        report = report_for(works=rows)
        totals = {c: (n, t, u) for c, n, t, u
                  in report.totals_by_category()}
        self.assertEqual(totals["maintenance"], (2, 350.50, 0))
        self.assertEqual(totals["major"], (1, 9000.00, 0))
        self.assertEqual(totals["inspection"], (1, 0.00, 1))
        self.assertEqual(totals["repair"], (0, 0.00, 0))
        self.assertEqual(report.logbook_total(), 9350.50)
        self.assertEqual(report.logbook_unknown_costs(), 1)

    def test_unrecognised_category_held_out_and_named(self):
        rows = [work(category="landscaping", cost=600.00),
                work(category="repair", cost=400.00)]
        report = report_for(works=rows)
        self.assertEqual(len(report.logbook_works()), 1)
        self.assertEqual(report.logbook_total(), 400.00)
        held = report.unrecognised_works()
        self.assertEqual(len(held), 1)
        self.assertEqual(held[0].category, "landscaping")
        data = logbook_dict(report, TODAY)
        self.assertEqual(len(data["unrecognised_works"]), 1)

    def test_other_buildings_works_excluded(self):
        rows = [work(building_id="B-2"), work(building_id="B-1")]
        report = report_for(works=rows)
        self.assertEqual(len(report.logbook_works()), 1)


# --- study clock ---------------------------------------------------------------------

class StudyClockTests(unittest.TestCase):

    def test_band_boundaries(self):
        self.assertEqual(study_band(0), 7)
        self.assertEqual(study_band(7), 7)
        self.assertEqual(study_band(8), 30)
        self.assertEqual(study_band(30), 30)
        self.assertEqual(study_band(31), 90)
        self.assertEqual(study_band(90), 90)
        self.assertIsNone(study_band(91))
        self.assertIsNone(study_band(-1))

    def test_add_years_leap_anchor(self):
        self.assertEqual(add_years(date(2024, 2, 29), 5),
                         date(2029, 2, 28))
        self.assertEqual(add_years(date(2023, 4, 15), 5),
                         date(2028, 4, 15))

    def test_due_soon_carries_tightest_band(self):
        cfg = study(last_study_date=date(2022, 1, 2),
                    study_cycle_years=5)
        report = report_for(cfg=cfg)
        self.assertEqual(report.clock.status, "due_soon")
        self.assertEqual(report.clock.next_due_date,
                         date(2027, 1, 2))
        self.assertEqual(report.clock.days_to_due, 20)
        self.assertEqual(report.clock.band, 30)

    def test_overdue_named_with_days(self):
        cfg = study(last_study_date=date(2021, 1, 20),
                    study_cycle_years=5)
        report = report_for(cfg=cfg)
        self.assertEqual(report.clock.status, "overdue")
        self.assertEqual(report.clock.days_overdue, 327)
        self.assertIsNone(report.clock.band)

    def test_no_study_on_file_reads_unknown(self):
        report = report_for(cfg=None)
        self.assertEqual(report.clock.status, "unknown")
        self.assertIsNone(report.clock.next_due_date)

    def test_study_date_without_cycle_reads_unknown(self):
        cfg = study(last_study_date=date(2024, 1, 1),
                    study_cycle_years=None)
        report = report_for(cfg=cfg)
        self.assertEqual(report.clock.status, "unknown")
        self.assertEqual(report.clock.last_study_date,
                         date(2024, 1, 1))
        self.assertIsNone(report.clock.next_due_date)


# --- fund arithmetic ---------------------------------------------------------------------

class FundTests(unittest.TestCase):

    def test_balance_is_contributions_minus_expenditures(self):
        rows = [fund(amount=10000.00),
                fund(amount=12000.00),
                fund(kind="expenditure", amount=4500.00)]
        report = report_for(funds=rows)
        position = report.fund_position("reserve")
        self.assertEqual(position.contributions, 22000.00)
        self.assertEqual(position.expenditures, 4500.00)
        self.assertEqual(position.balance, 17500.00)
        self.assertEqual(position.records, 3)

    def test_funds_kept_separate_by_type(self):
        rows = [fund(fund_type="reserve", amount=1000.00),
                fund(fund_type="contingency", amount=200.00)]
        report = report_for(funds=rows)
        self.assertEqual(report.fund_position("reserve").balance,
                         1000.00)
        self.assertEqual(
            report.fund_position("contingency").balance, 200.00)

    def test_no_records_reads_no_records_never_zero(self):
        report = report_for(funds=[])
        position = report.fund_position("reserve")
        self.assertFalse(position.has_records)
        self.assertIsNone(position.balance)
        data = attestation_dict(report, TODAY)
        reserve = [f for f in data["funds"]
                   if f["fund_type"] == "reserve"][0]
        self.assertIsNone(reserve["contributions"])
        self.assertIsNone(reserve["balance"])

    def test_unknown_amount_counted_and_excluded(self):
        rows = [fund(amount=None), fund(amount=3000.00)]
        report = report_for(funds=rows)
        position = report.fund_position("reserve")
        self.assertEqual(position.records, 2)
        self.assertEqual(position.unknown_amounts, 1)
        self.assertEqual(position.balance, 3000.00)

    def test_records_without_amounts_prove_no_position(self):
        rows = [fund(amount=None)]
        report = report_for(funds=rows)
        position = report.fund_position("reserve")
        self.assertTrue(position.has_records)
        self.assertIsNone(position.balance)

    def test_unrecognised_fund_record_held_out(self):
        rows = [fund(fund_type="sinking", amount=9999.00),
                fund(amount=1000.00)]
        report = report_for(funds=rows)
        self.assertEqual(report.fund_position("reserve").balance,
                         1000.00)
        self.assertEqual(len(report.unrecognised_funds()), 1)


# --- contribution tracking ------------------------------------------------------------------

class TrackingTests(unittest.TestCase):

    def test_levies_counted_against_clock(self):
        cfg = study(last_study_date=date(2023, 4, 15),
                    study_cycle_years=5)
        rows = [fund(record_date=date(2023, 5, 1),
                     amount=100.00),
                fund(record_date=date(2024, 5, 1),
                     amount=100.00),
                fund(record_date=date(2025, 5, 1),
                     amount=100.00),
                fund(record_date=date(2026, 5, 1),
                     amount=100.00),
                fund(record_date=date(2022, 5, 1),
                     amount=999.00)]
        report = report_for(funds=rows, cfg=cfg)
        tracking = report.tracking
        self.assertEqual(tracking.status, "tracked")
        self.assertEqual(tracking.levies_on_file, 4)
        self.assertEqual(tracking.levies_total, 400.00)
        self.assertEqual(tracking.levies_expected, 3)
        self.assertEqual(tracking.shortfall, 0)

    def test_shortfall_flagged_with_both_numbers(self):
        cfg = study(last_study_date=date(2021, 1, 20),
                    study_cycle_years=5)
        rows = [fund(record_date=date(2021, 3, 1)),
                fund(record_date=date(2022, 3, 1)),
                fund(record_date=date(2023, 3, 1))]
        report = report_for(funds=rows, cfg=cfg)
        self.assertEqual(report.tracking.levies_expected, 5)
        self.assertEqual(report.tracking.levies_on_file, 3)
        self.assertEqual(report.tracking.shortfall, 2)

    def test_tracking_unknown_without_study(self):
        report = report_for(funds=[fund()], cfg=None)
        self.assertEqual(report.tracking.status, "unknown")
        self.assertIsNone(report.tracking.levies_expected)


# --- attestation assembly ----------------------------------------------------------------------

class AttestationTests(unittest.TestCase):

    def _full_report(self):
        cfg = study(
            planned_works=[],
            special_contributions="Voted 2026-02-10 text",
            litigation_note="", arrears_total=750.00)
        from condo_logbook.model import PlannedWork
        cfg.planned_works = [PlannedWork(
            description="Roof replacement", expected_year=2029,
            estimated_cost=240000.00)]
        rows_f = [fund(amount=20000.00),
                  fund(kind="expenditure", amount=5000.00),
                  fund(fund_type="contingency", amount=3000.00)]
        rows_w = [work(work_date=date(2026, 9, 30))]
        return report_for(works=rows_w, funds=rows_f, cfg=cfg)

    def test_attestation_complete_no_gaps(self):
        report = self._full_report()
        data = attestation_dict(report, TODAY)
        self.assertEqual(data["gaps"], [])
        funds = {f["fund_type"]: f for f in data["funds"]}
        self.assertEqual(funds["reserve"]["balance"], 15000.00)
        self.assertEqual(funds["contingency"]["balance"],
                         3000.00)
        self.assertEqual(
            data["planned_major_works"][0]["description"],
            "Roof replacement")
        self.assertEqual(data["special_contributions_voted"],
                         "Voted 2026-02-10 text")
        self.assertEqual(data["litigation"], "")
        self.assertEqual(data["arrears_total"], 750.00)
        self.assertEqual(
            data["logbook_currency"]["works_on_logbook"], 1)
        self.assertEqual(
            data["logbook_currency"]["last_work_date"],
            "2026-09-30")
        self.assertEqual(data["study_status"]["status"],
                         "on_schedule")

    def test_attestation_names_every_gap(self):
        report = report_for(cfg=None)
        data = attestation_dict(report, TODAY)
        gaps = " ".join(data["gaps"])
        self.assertIn("study status unknown", gaps)
        self.assertIn("reserve fund: no records", gaps)
        self.assertIn("contingency fund: no records", gaps)
        self.assertIn("arrears: not on file", gaps)
        self.assertIn("logbook: no works", gaps)
        self.assertEqual(data["study_status"]["status"],
                         "unknown")


# --- clean book: zero overdue flags -------------------------------------------------------------

class CleanBookTests(unittest.TestCase):

    def test_fully_current_book_has_zero_overdue_flags(self):
        cfg = study(last_study_date=date(2025, 3, 1),
                    study_cycle_years=5,
                    arrears_total=0.00)
        rows_f = [fund(record_date=date(2025, 4, 1),
                       amount=8000.00),
                  fund(fund_type="contingency",
                       record_date=date(2025, 4, 1),
                       amount=1200.00)]
        rows_w = [work(category="inspection",
                       work_date=date(2026, 11, 2))]
        report = report_for(works=rows_w, funds=rows_f, cfg=cfg)
        self.assertEqual(report.clock.status, "on_schedule")
        self.assertIsNone(report.clock.days_overdue)
        self.assertTrue(report.is_current())
        self.assertEqual(report.tracking.shortfall, 0)
        self.assertEqual(report.attestation_gaps(), [])
        self.assertEqual(report.unrecognised_works(), [])
        self.assertEqual(report.unrecognised_funds(), [])


# --- sample demo, end to end -----------------------------------------------------------------------

class SampleDemoTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.buildings = load_buildings(
            SAMPLES / "buildings-sample.csv")
        cls.works = load_works(SAMPLES / "works-sample.csv")
        cls.funds = load_funds(SAMPLES / "funds-sample.csv")
        cls.studies = load_studies(
            SAMPLES / "studies-sample.csv")
        cls.reports = {
            b.building_id: analyze_building(
                b, cls.works, cls.funds,
                cls.studies.get(b.building_id), TODAY)
            for b in cls.buildings
        }

    def test_json_studies_match_csv_studies(self):
        from_json = load_studies(
            SAMPLES / "studies-sample.json")
        for key, cfg in self.studies.items():
            other = from_json[key]
            self.assertEqual(cfg.last_study_date,
                             other.last_study_date)
            self.assertEqual(cfg.study_cycle_years,
                             other.study_cycle_years)
            self.assertEqual(len(cfg.planned_works),
                             len(other.planned_works))
            self.assertEqual(cfg.arrears_total,
                             other.arrears_total)

    def test_erables_current_book(self):
        report = self.reports["B-01"]
        self.assertEqual(len(report.logbook_works()), 5)
        self.assertEqual(report.logbook_total(), 58115.75)
        totals = {c: t for c, n, t, u
                  in report.totals_by_category()}
        self.assertEqual(totals["major"], 48200.00)
        self.assertEqual(totals["maintenance"], 2215.75)
        reserve = report.fund_position("reserve")
        self.assertEqual(reserve.contributions, 75000.00)
        self.assertEqual(reserve.expenditures, 48200.00)
        self.assertEqual(reserve.balance, 26800.00)
        self.assertEqual(
            report.fund_position("contingency").balance,
            8280.00)
        self.assertEqual(report.clock.status, "on_schedule")
        self.assertEqual(report.clock.next_due_date,
                         date(2028, 4, 15))
        self.assertEqual(report.clock.days_to_due, 489)
        self.assertEqual(report.tracking.levies_on_file, 4)
        self.assertEqual(report.tracking.levies_expected, 3)
        self.assertEqual(report.tracking.shortfall, 0)
        self.assertEqual(report.attestation_gaps(), [])
        self.assertEqual(report.last_work_date(),
                         date(2026, 9, 30))

    def test_saint_laurent_overdue_study(self):
        report = self.reports["B-02"]
        self.assertEqual(len(report.logbook_works()), 3)
        self.assertEqual(report.logbook_total(), 101830.75)
        self.assertEqual(report.clock.status, "overdue")
        self.assertEqual(report.clock.days_overdue, 327)
        self.assertEqual(
            report.fund_position("reserve").balance, 32500.00)
        self.assertEqual(
            report.fund_position("contingency").balance,
            19200.00)
        self.assertEqual(report.tracking.levies_on_file, 3)
        self.assertEqual(report.tracking.levies_expected, 5)
        self.assertEqual(report.tracking.shortfall, 2)
        data = attestation_dict(report, TODAY)
        self.assertEqual(data["arrears_total"], 12450.75)
        self.assertEqual(data["gaps"], [])

    def test_pins_all_gaps_named(self):
        report = self.reports["B-03"]
        self.assertEqual(len(report.logbook_works()), 1)
        self.assertEqual(report.logbook_total(), 1450.00)
        self.assertEqual(len(report.unrecognised_works()), 1)
        self.assertEqual(report.clock.status, "unknown")
        self.assertIsNone(
            report.fund_position("reserve").balance)
        self.assertFalse(
            report.fund_position("contingency").has_records)
        self.assertEqual(report.tracking.status, "unknown")
        gaps = " ".join(report.attestation_gaps())
        self.assertIn("study status unknown", gaps)
        self.assertIn("reserve fund: no records", gaps)
        self.assertIn("arrears: not on file", gaps)


if __name__ == "__main__":
    unittest.main()
