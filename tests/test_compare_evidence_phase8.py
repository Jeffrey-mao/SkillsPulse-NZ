"""Comparison period coverage and display-bound export (actual reviewed data)."""
import csv
import io
import json
from pathlib import Path
import shutil
import tempfile
import threading
import unittest
import urllib.error
import urllib.parse
import urllib.request

from skillspulse.compare import compare
from skillspulse.evidence import decorate
from skillspulse.query_cache import list_releases
from skillspulse.server import create_server
from skillspulse.workspace import freeze, sha

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "data" / "skillspulse.sqlite3"
REGION_IDS = ["HLFQ.S2F3QC", "HLFQ.S2F3QB"]


class CompareEvidencePhase8(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        directory = Path(cls.temp.name)
        cls.db = directory / "comparison.sqlite3"
        shutil.copy2(DB, cls.db)
        cls.releases = {r["dataset"]: r["id"] for r in list_releases(cls.db)}
        cls.lms = cls.releases["stats-lms"]
        cls.bed = cls.releases["stats-bed"]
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

    def url(self, path, params):
        return self.origin + path + "?" + urllib.parse.urlencode(params)

    def get(self, path, params):
        with urllib.request.urlopen(self.url(path, params), timeout=8) as r:
            return json.load(r)

    def raw_csv(self, params):
        with urllib.request.urlopen(self.url("/api/compare-csv", params), timeout=8) as r:
            self.assertIn("attachment", r.headers["Content-Disposition"])
            self.assertIn("text/csv", r.headers["Content-Type"])
            content = r.read()
        self.assertTrue(content.startswith(b"\xef\xbb\xbf"))
        return list(csv.DictReader(io.StringIO(content.decode("utf-8-sig"))))

    def test_common_quarters_and_numeric_coverage(self):
        result = compare(self.db, self.lms, REGION_IDS)
        self.assertEqual(result["period"], "2026-Q3")
        self.assertIn("2025-Q4", result["available_periods"])
        self.assertEqual(result["coverage"], {
            "status": "complete", "selected_count": 2, "published_count": 2,
            "numeric_count": 2,
        })
        old = compare(self.db, self.lms, REGION_IDS, "2025-Q4")
        self.assertEqual(old["period"], "2025-Q4")
        self.assertEqual(old["coverage"]["status"], "complete")
        future = compare(self.db, self.lms, REGION_IDS, "2027-Q1")
        self.assertEqual(future["period"], "2027-Q1")
        self.assertEqual(future["coverage"], {
            "status": "not_common", "selected_count": 2, "published_count": 0,
            "numeric_count": 0,
        })
        self.assertTrue(all(r["value"] is None for r in future["rows"]))

    def test_suppressed_common_period_is_partial_not_zero(self):
        result = compare(self.db, self.bed, ["BDCQ.SEE3999A", "BDCQ.SEE3063A"], "2011-Q2")
        self.assertIn("2011-Q2", result["available_periods"])
        self.assertEqual(result["coverage"], {
            "status": "partial", "selected_count": 2, "published_count": 2,
            "numeric_count": 1,
        })
        self.assertIsNone(result["rows"][0]["value"])
        self.assertIn("Suppressed", result["rows"][0]["status"])
        self.assertEqual(result["rows"][1]["value"], 12605)
        params = {"release": self.bed, "series": "BDCQ.SEE3999A,BDCQ.SEE3063A",
                  "period": "2011-Q2", "digest": decorate(result)["evidence_digest"]}
        rows = self.raw_csv(params)
        self.assertEqual(rows[0]["value"], "")
        self.assertIn("Suppressed", rows[0]["status"])
        self.assertEqual(rows[0]["comparison_status"], "partial")
        self.assertEqual(rows[0]["numeric_count"], "1")

    def test_display_bound_csv_exact_provenance_and_resolved_quarter(self):
        params = {"release": self.lms, "series": ",".join(REGION_IDS)}
        shown = self.get("/api/compare", params)
        verified = params | {"period": shown["period"], "digest": shown["evidence_digest"]}
        rows = self.raw_csv(verified)
        self.assertEqual(len(rows), 2)
        for row in rows:
            self.assertEqual(row["period"], shown["period"])
            self.assertEqual(row["release_id"], self.lms)
            self.assertEqual(row["source_sha256"], shown["release"]["sha256"])
            self.assertEqual(row["evidence_sha256"], shown["evidence_digest"])
            self.assertEqual(row["export_verification"], "matched_display")
            self.assertEqual(row["published_count"], "2")
            self.assertEqual(row["comparison_status"], "complete")
            self.assertIn("Missing values are not zero", row["warning_en"])
            self.assertIn("缺失不是零", row["warning_zh"])
            self.assertTrue(row["caveat"])
        self.assertEqual(float(rows[0]["value"]), shown["rows"][0]["value"])

    def test_stale_tampered_or_changed_display_export_is_refused(self):
        params = {"release": self.lms, "series": ",".join(REGION_IDS), "period": "2026-Q3"}
        shown = self.get("/api/compare", params)
        digest = shown["evidence_digest"]
        for update in ({"digest": "0" * 64}, {"digest": "invalid"},
                       {"digest": digest, "period": "2025-Q4"},
                       {"digest": digest, "series": ",".join(reversed(REGION_IDS))}):
            with self.subTest(update=update), self.assertRaises(urllib.error.HTTPError) as cm:
                self.raw_csv(params | update)
            self.assertEqual(cm.exception.code, 409)
        with self.assertRaises(urllib.error.HTTPError) as cm:
            self.raw_csv({"release": self.lms, "series": ",".join(REGION_IDS), "digest": digest})
        self.assertEqual(cm.exception.code, 400)

    def test_legacy_export_marked_recomputed_not_display_verified(self):
        rows = self.raw_csv({"release": self.lms, "series": ",".join(REGION_IDS)})
        self.assertEqual(rows[0]["period"], "2026-Q3")
        self.assertEqual(rows[0]["export_verification"], "unbound_recomputed")

    def test_phase7_saved_evidence_digest_unchanged(self):
        ref = {"kind": "comparison", "release": self.lms, "series": REGION_IDS,
               "period": "2026-Q3"}
        self.assertEqual(sha(freeze(self.db, ref)),
                         "235d71cd03aff57b0db714c0ed989c1ee406d1f75a0e099a1b6433dd1435b992")

    def test_spreadsheet_text_neutralized_and_numeric_negative_kept(self):
        from skillspulse.compare import comparison_csv
        result = compare(self.db, self.lms, REGION_IDS)
        result["rows"][0]["label"] = "=HYPERLINK(\"https://example.invalid\")"
        result["rows"][0]["caveat"] = " \t+1"
        result["rows"][0]["value"] = -12.5
        rows = list(csv.DictReader(io.StringIO(
            comparison_csv(decorate(result), verified=True).decode("utf-8-sig"))))
        self.assertTrue(rows[0]["scope"].startswith("'="))
        self.assertTrue(rows[0]["caveat"].startswith("'"))
        self.assertEqual(rows[0]["value"], "-12.5")


if __name__ == "__main__":
    unittest.main()
