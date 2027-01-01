"""Observed two-quarter differences; no changes to existing snapshot receipts."""
import csv
import io
import json
from pathlib import Path
import shutil
import tempfile
import threading
import unittest
from unittest.mock import patch
import urllib.error
import urllib.parse
import urllib.request

from skillspulse.compare import compare, compare_change, comparison_change_csv
from skillspulse.evidence import decorate
from skillspulse.query_cache import list_releases
from skillspulse.server import create_server
from skillspulse.workspace import freeze, sha

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "data" / "skillspulse.sqlite3"
REGIONS = ["HLFQ.S2F3QC", "HLFQ.S2F3QB"]
INDUSTRIES = ["figure-82f7844ed085d812", "figure-9d4e2e4c64601230"]
DISTRICTS = ["BDCQ.SEE3999A", "BDCQ.SEE3063A"]


class CompareChangePhase9(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        directory = Path(cls.temp.name)
        cls.db = directory / "comparison.sqlite3"
        shutil.copy2(DB, cls.db)
        cls.releases = {r["dataset"]: r["id"] for r in list_releases(cls.db)}
        cls.lms = cls.releases["stats-lms"]
        cls.bed = cls.releases["stats-bed"]
        cls.industry = cls.releases["mbie-historical-industry"]
        cls.server = create_server(cls.db, port=0, workspace_path=directory / "workspaces.json")
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.origin = f"http://127.0.0.1:{cls.server.server_address[1]}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join()
        cls.temp.cleanup()

    def params(self, **changes):
        return {"release": self.lms, "series": ",".join(REGIONS),
                "start": "2025-Q4", "end": "2026-Q3"} | changes

    def request(self, path, params):
        return urllib.request.urlopen(self.origin + path + "?" +
                                      urllib.parse.urlencode(params), timeout=8)

    def get(self, path, params):
        with self.request(path, params) as response:
            return json.load(response)

    def get_csv(self, params):
        with self.request("/api/compare-change-csv", params) as response:
            self.assertIn("attachment", response.headers["Content-Disposition"])
            self.assertIn("text/csv", response.headers["Content-Type"])
            body = response.read()
        self.assertTrue(body.startswith(b"\xef\xbb\xbf"))
        return list(csv.DictReader(io.StringIO(body.decode("utf-8-sig"))))

    def test_observed_rate_difference_percentage_points_and_seasonality(self):
        result = compare_change(self.db, self.lms, REGIONS, "2025-Q4", "2026-Q3")
        self.assertEqual((result["start"], result["end"], result["elapsed_quarters"]),
                         ("2025-Q4", "2026-Q3", 3))
        self.assertEqual(result["delta_unit"], "percentage points")
        self.assertEqual(result["delta_unit_zh"], "个百分点")
        self.assertEqual(result["rows"][0]["start_value"], 5.9)
        self.assertEqual(result["rows"][0]["end_value"], 6.3)
        self.assertEqual(result["rows"][0]["delta"], 0.4)
        self.assertEqual(result["rows"][1]["delta"], -0.1)
        self.assertEqual(result["coverage"], {
            "status": "complete", "selected_count": 2, "start_numeric_count": 2,
            "end_numeric_count": 2, "paired_numeric_count": 2,
        })
        self.assertIn("seasonal", result["warning_en"].lower())
        self.assertIn("not annualised", result["warning_en"])
        self.assertIn("not a forecast", result["warning_en"])
        self.assertIn("季节", result["warning_zh"])

    def test_historic_index_difference_is_index_points_not_vacancy_or_percent_growth(self):
        result = compare_change(self.db, self.industry, INDUSTRIES, "2024-Q4", "2025-Q4")
        self.assertEqual(result["delta_unit"], "index points")
        self.assertEqual(result["rows"][0]["delta"], 19.2)
        self.assertEqual(result["rows"][1]["delta"], 5.47)
        self.assertEqual(result["elapsed_quarters"], 4)
        self.assertIn("not absolute demand", result["warning_en"])

    def test_suppressed_source_pair_yields_no_delta_and_count_is_absolute(self):
        result = compare_change(self.db, self.bed, DISTRICTS, "2011-Q2", "2011-Q3")
        self.assertEqual(result["delta_unit"], "Filled jobs (count)")
        self.assertEqual(result["coverage"]["paired_numeric_count"], 1)
        self.assertEqual(result["coverage"]["status"], "partial")
        missing, numeric = result["rows"]
        self.assertIsNone(missing["start_value"])
        self.assertIsNone(missing["end_value"])
        self.assertIsNone(missing["delta"])
        self.assertIn("Suppressed", missing["start_status"])
        self.assertEqual(missing["delta_status"], "missing_source_value")
        self.assertEqual(numeric["delta"], 586)
        self.assertEqual(numeric["delta_status"], "observed_difference")
        self.assertIn("Missing is not zero", result["warning_en"])

    def test_synthetic_single_missing_endpoint_and_zero_numeric_pairs(self):
        # Use two actual reviewed snapshots, then simulate a missing endpoint
        # in copies. The source dataset is not modified.
        first=compare(self.db,self.lms,REGIONS,'2025-Q4')
        last=compare(self.db,self.lms,REGIONS,'2026-Q3')
        first['rows'][0]['value']=None;first['rows'][0]['status']='Synthetic missing'
        with patch('skillspulse.compare.compare',side_effect=[first,last]):
            result=compare_change(self.db,self.lms,REGIONS,'2025-Q4','2026-Q3')
        self.assertIsNone(result['rows'][0]['delta'])
        self.assertEqual(result['rows'][0]['end_value'],6.3)
        self.assertEqual(result['coverage']['status'],'partial')
        last['rows'][1]['value']=None;last['rows'][1]['status']='Synthetic missing'
        with patch('skillspulse.compare.compare',side_effect=[first,last]):
            result=compare_change(self.db,self.lms,REGIONS,'2025-Q4','2026-Q3')
        self.assertEqual(result['coverage']['status'],'no_numeric_pairs')
        self.assertEqual(result['coverage']['paired_numeric_count'],0)
        self.assertTrue(all(x['delta'] is None for x in result['rows']))

    def test_must_have_ordered_distinct_common_quarters_and_compatible_series(self):
        for first, last in (("", "2026-Q3"), ("2026-Q3", "2026-Q3"),
                            ("2026-Q3", "2025-Q3"), ("2025-Q3", "2027-Q1"),
                            ("2025-Q5", "2026-Q3")):
            with self.subTest(first=first, last=last), self.assertRaises(ValueError):
                compare_change(self.db, self.lms, REGIONS, first, last)
        with self.assertRaises(ValueError):
            compare_change(self.db, self.lms, [REGIONS[0], "HLFQ.S2H3QC"],
                           "2025-Q3", "2026-Q3")
        with self.assertRaises(ValueError):
            compare_change(self.db, self.bed, DISTRICTS, "2011-Q2", "2025-Q4")
        with self.assertRaises(urllib.error.HTTPError) as cm:
            self.get("/api/compare-change", self.params(end="2027-Q1"))
        self.assertEqual(cm.exception.code, 400)

    def test_csv_required_display_digest_exact_two_quarters_source_and_delta(self):
        params = self.params()
        shown = self.get("/api/compare-change", params)
        digest = shown["evidence_digest"]
        rows = self.get_csv(params | {"digest": digest})
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["start_period"], "2025-Q4")
        self.assertEqual(rows[0]["end_period"], "2026-Q3")
        self.assertEqual(rows[0]["value_unit"], "Percent rate")
        self.assertEqual(rows[0]["delta_unit"], "percentage points")
        self.assertEqual(rows[0]["delta"], "0.4")
        self.assertEqual(rows[1]["delta"], "-0.1")
        for row in rows:
            self.assertEqual(row["evidence_sha256"], digest)
            self.assertEqual(row["source_sha256"], shown["release"]["sha256"])
            self.assertEqual(row["export_verification"], "matched_display")
            self.assertEqual(row["release_id"], self.lms)
            self.assertEqual(row["paired_numeric_count"], "2")
            self.assertIn("not a forecast", row["warning_en"])
            self.assertTrue(row["caveat"])
        with self.assertRaises(urllib.error.HTTPError) as cm:
            self.get_csv(params)
        self.assertEqual(cm.exception.code, 400)
        for changes in ({"digest": "0"*64}, {"digest": "invalid"},
                        {"digest": digest, "start": "2025-Q3"},
                        {"digest": digest, "series": ",".join(reversed(REGIONS))}):
            with self.subTest(changes=changes), self.assertRaises(urllib.error.HTTPError) as cm:
                self.get_csv(params | changes)
            self.assertEqual(cm.exception.code, 409)

    def test_unchanged_phase8_single_quarter_and_saved_workspace_receipt(self):
        result = decorate(compare(self.db, self.lms, REGIONS, "2026-Q3"))
        self.assertEqual(result["evidence_digest"],
                         "5467456379f1311b795ab3cb1981f45c060649cd6ee91c3ff892244357b429a7")
        ref = {"kind": "comparison", "release": self.lms, "series": REGIONS,
               "period": "2026-Q3"}
        self.assertEqual(sha(freeze(self.db, ref)),
                         "235d71cd03aff57b0db714c0ed989c1ee406d1f75a0e099a1b6433dd1435b992")

    def test_csv_suppressed_blank_and_formula_text_neutralized(self):
        result = compare_change(self.db, self.bed, DISTRICTS, "2011-Q2", "2011-Q3")
        result["rows"][0]["label"] = "=synthetic expression"
        rows = list(csv.DictReader(io.StringIO(comparison_change_csv(
            decorate(result)).decode("utf-8-sig"))))
        self.assertTrue(rows[0]["scope"].startswith("'="))
        self.assertEqual(rows[0]["delta"], "")
        self.assertEqual(rows[0]["start_value"], "")
        self.assertEqual(rows[0]["end_value"], "")
        self.assertEqual(rows[0]["delta_status"], "missing_source_value")
        self.assertIn("Suppressed", rows[0]["start_status"])
        self.assertEqual(float(rows[1]["delta"]), 586)


if __name__ == "__main__":
    unittest.main()
