"""Real Chromium: two-quarter changes, truthful export and bilingual controls."""
from pathlib import Path
import csv
import io
import json
import os
import shutil
import tempfile
import threading
import urllib.parse
from playwright.sync_api import sync_playwright, expect
from skillspulse.server import create_server

ROOT = Path(__file__).resolve().parents[1]
checks, errors, outside = [], [], []
with tempfile.TemporaryDirectory() as temp:
    directory = Path(temp)
    db = directory / "comparison.sqlite3"
    shutil.copy2(ROOT / "data/skillspulse.sqlite3", db)
    server = create_server(db, port=0, workspace_path=directory / "workspaces.json")
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    origin = f"http://127.0.0.1:{server.server_address[1]}"
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(executable_path=os.environ.get("SKILLSPULSE_CHROMIUM"),
                                        headless=True,
                                        args=["--no-sandbox", "--disable-background-networking"])
            context = browser.new_context(viewport={"width": 1280, "height": 900},
                                          accept_downloads=True)
            page = context.new_page()
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.on("request", lambda r: outside.append(r.url) if not r.url.startswith(origin) else None)
            page.goto(origin+'#all')
            expect(page.locator("#latest")).to_have_text("2,270,691")
            page.locator("#compare-change-details summary").click()
            expect(page.locator("#compare-change-run")).to_be_disabled()

            page.locator("#release").select_option(value="stats-lms-97abb87d829a463fc3cc")
            expect(page.locator("#group option").filter(has_text="Region")).to_have_count(1)
            page.locator("#group").select_option("Region")
            page.locator("#metric").select_option("Unemployment rate")
            page.locator('#compare-options input[value="HLFQ.S2F3QC"]').check()
            page.locator('#compare-options input[value="HLFQ.S2F3QB"]').check()
            expect(page.locator("#compare-change-start")).to_be_enabled()
            expect(page.locator("#compare-change-end")).to_be_enabled()
            expect(page.locator("#compare-change-start")).to_have_value("")
            expect(page.locator("#compare-change-end option[value='2027-Q1']")).to_have_count(0)
            page.locator("#compare-change-start").select_option("2026-Q3")
            page.locator("#compare-change-end").select_option("2025-Q4")
            expect(page.locator("#compare-change-run")).to_be_disabled()
            expect(page.locator("#compare-change-hint")).to_contain_text("earlier")
            page.locator("#compare-change-start").select_option("2025-Q4")
            page.locator("#compare-change-end").select_option("2026-Q3")
            expect(page.locator("#compare-change-run")).to_be_enabled()
            page.locator("#compare-change-run").click()
            expect(page.locator("#compare-change-period-label")).to_contain_text("2025-Q4 → 2026-Q3")
            expect(page.locator("#compare-change-delta-heading")).to_contain_text("percentage points")
            expect(page.locator("#compare-change-rows tr").filter(has_text="Waikato")).to_contain_text("+0.4")
            expect(page.locator("#compare-change-rows tr").filter(has_text="Auckland")).to_contain_text("-0.1")
            expect(page.locator("#compare-change-coverage")).to_contain_text("Numeric differences available: 2/2")
            expect(page.locator("#compare-change-warning")).to_contain_text("seasonal variation")
            checks.append("Explicit ordered common-quarter pair and actual signed percentage-point differences")

            href = page.locator("#compare-change-download").get_attribute("href")
            query = urllib.parse.parse_qs(urllib.parse.urlsplit(href).query)
            assert query["start"] == ["2025-Q4"] and query["end"] == ["2026-Q3"]
            assert len(query["digest"][0]) == 64
            with page.expect_download() as info:
                page.locator("#compare-change-download").click()
            records = list(csv.DictReader(io.StringIO(
                Path(info.value.path()).read_text(encoding="utf-8-sig"))))
            assert len(records) == 2 and all(r["evidence_sha256"] == query["digest"][0] and
                                            r["export_verification"] == "matched_display" for r in records)
            assert {r["delta"] for r in records} == {"0.4", "-0.1"}
            expect(page.locator("#compare-change-export-status")).to_contain_text("displayed evidence")
            page.locator("#compare-change-download").evaluate(
                "el=>{let u=new URL(el.href);u.searchParams.set('digest','0'.repeat(64));el.href=u.toString()}")
            with page.expect_response(lambda r: "/api/compare-change-csv?" in r.url and r.status == 409):
                page.locator("#compare-change-download").click()
            expect(page.locator("#compare-change-export-status")).to_contain_text("Recalculate")
            page.locator("#compare-change-run").click()
            expect(page.locator("#compare-change-download")).to_be_visible()
            checks.append("Verified two-endpoint evidence CSV and actual HTTP 409 for tampered receipt")

            page.locator("#compare-run").click()
            expect(page.locator("#compare-period-label")).to_contain_text("2026-Q3")
            expect(page.locator("#compare-result")).to_be_visible()
            expect(page.locator("#compare-change-result")).to_be_visible()
            page.locator("#compare-change-start").select_option("2025-Q3")
            expect(page.locator("#compare-change-result")).to_be_hidden()
            expect(page.locator("#compare-change-download")).to_be_hidden()
            expect(page.locator("#compare-result")).to_be_visible()
            page.locator("#compare-change-run").click()
            expect(page.locator("#compare-change-period-label")).to_contain_text("2025-Q3")
            expect(page.locator("#compare-change-rows tr").filter(has_text="Waikato")).to_contain_text("+0.1")
            expect(page.locator("#compare-save")).to_be_enabled()
            checks.append("Independent one-quarter snapshot/workspace save and invalidated stale two-quarter result")

            page.locator("#release").select_option(value="stats-bed-7d35955a17e17a6cbf14")
            expect(page.locator("#group option").filter(has_text="Territorial authority")).to_have_count(1)
            page.locator("#group").select_option("Territorial authority")
            page.locator("#metric").select_option("Filled jobs (workplace location based)")
            page.locator("#adjustment").select_option("Actual")
            page.locator('#compare-options input[value="BDCQ.SEE3999A"]').check()
            page.locator('#compare-options input[value="BDCQ.SEE3063A"]').check()
            expect(page.locator("#compare-change-result")).to_be_hidden()
            expect(page.locator("#compare-change-start")).to_be_enabled()
            page.locator("#compare-change-start").select_option("2011-Q2")
            page.locator("#compare-change-end").select_option("2011-Q3")
            page.locator("#compare-change-run").click()
            expect(page.locator("#compare-change-coverage")).to_contain_text("Numeric differences available: 1/2")
            suppressed = page.locator("#compare-change-rows tr").filter(has_text="Area Outside")
            expect(suppressed).to_contain_text("Suppressed")
            expect(suppressed).to_contain_text("Missing source value")
            expect(page.locator("#compare-change-rows tr").filter(has_text="Ashburton")).to_contain_text("+586")
            with page.expect_download() as info:
                page.locator("#compare-change-download").click()
            records = list(csv.DictReader(io.StringIO(
                Path(info.value.path()).read_text(encoding="utf-8-sig"))))
            unavailable = next(r for r in records if r["series"] == "BDCQ.SEE3999A")
            assert unavailable["start_value"] == unavailable["end_value"] == unavailable["delta"] == ""
            assert unavailable["delta_status"] == "missing_source_value"
            checks.append("Actual suppressed source cell pair remains blank and counterpart uses absolute source unit")

            page.locator("#lang").click()
            expect(page.locator("#compare-change-coverage")).to_contain_text("可计算的数值差: 1/2")
            expect(page.locator("#compare-change-warning")).to_contain_text("缺失不是零")
            expect(page.locator("#compare-change-start")).to_have_value("2011-Q2")
            expect(page.locator("#compare-change-end")).to_have_value("2011-Q3")
            page.set_viewport_size({"width": 390, "height": 844})
            page.locator("#compare-change-end").focus()
            expect(page.locator("#compare-change-end")).to_be_focused()
            assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
            (ROOT / "artifacts").mkdir(exist_ok=True)
            page.locator("#compare-change-details").screenshot(
                path=str(ROOT / "artifacts/phase9-changes-zh-mobile.png"))
            page.set_viewport_size({"width": 1280, "height": 900})
            page.locator("#lang").click()
            expect(page.locator("#compare-change-period-label")).to_contain_text("2011-Q2 → 2011-Q3")
            checks.append("Language switch preserves result and both selectors; narrow keyboard focus and no overflow")

            page.locator("#release").select_option(value="mbie-historical-industry-cbf501fe9d1923bfc709")
            expect(page.locator("#compare-options")).to_contain_text("Construction")
            page.locator('#compare-options input[value="figure-82f7844ed085d812"]').check()
            page.locator('#compare-options input[value="figure-9d4e2e4c64601230"]').check()
            expect(page.locator("#compare-change-start")).to_be_enabled()
            page.locator("#compare-change-start").select_option("2024-Q4")
            page.locator("#compare-change-end").select_option("2025-Q4")
            page.locator("#compare-change-run").click()
            expect(page.locator("#compare-change-delta-heading")).to_contain_text("index points")
            expect(page.locator("#compare-change-rows tr").filter(has_text="Construction")).to_contain_text("+19.2")
            expect(page.locator("#compare-change-rows tr").filter(has_text="Manufacturing")).to_contain_text("+5.47")
            expect(page.locator("#compare-change-warning")).to_contain_text("not absolute demand")
            page.locator("#compare-change-details").screenshot(
                path=str(ROOT / "artifacts/phase9-changes-en-desktop.png"))
            checks.append("Historical relative index change reported in index points, not vacancy counts")

            page.locator("#release").select_option(value="mbie-report-snapshot-c5d5e39f470f9afce22c")
            expect(page.locator("#group option").filter(has_text="Industry")).to_have_count(1)
            page.locator("#group").select_option("Industry")
            page.locator('#compare-options input[value="report-82f7844ed085d812"]').check()
            page.locator('#compare-options input[value="report-9d4e2e4c64601230"]').check()
            expect(page.locator("#compare-period-preset")).to_be_enabled()
            expect(page.locator("#compare-change-run")).to_be_disabled()
            expect(page.locator("#compare-change-start")).to_be_disabled()
            expect(page.locator("#compare-change-result")).to_be_hidden()
            expect(page.locator("#compare-change-hint")).to_contain_text("at least two")
            checks.append("One-quarter reviewed snapshot cannot fabricate an earlier endpoint or trend")

            assert not errors and not outside, (errors, outside)
            checks.append("No page errors or external browser network requests")
            browser.close()
    finally:
        server.shutdown()
        server.server_close()
        thread.join()

report = {"passed": len(checks), "checks": checks, "page_errors": errors,
          "outside_requests": outside}
print(json.dumps(report, ensure_ascii=False, indent=2))
(ROOT / "artifacts/phase9-changes-browser.json").write_text(
    json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
