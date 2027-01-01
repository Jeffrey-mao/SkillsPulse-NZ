"""Real verified Chromium against an isolated reviewed database copy."""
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
            page.locator("#release").select_option(
                label="Stats NZ Labour market statistics · September 2026 (selected HLFS & QES)")
            expect(page.locator("#group option").filter(has_text="Region")).to_have_count(1)
            page.locator("#group").select_option("Region")
            page.locator("#metric").select_option("Unemployment rate")
            expect(page.locator("#compare-period-preset")).to_be_disabled()
            page.locator('#compare-options input[value="HLFQ.S2F3QC"]').check()
            page.locator('#compare-options input[value="HLFQ.S2F3QB"]').check()
            expect(page.locator("#compare-period-preset")).to_be_enabled()
            expect(page.locator("#compare-period-preset option[value='2025-Q4']")).to_have_count(1)
            expect(page.locator("#compare-period-preset option[value='2027-Q1']")).to_have_count(0)
            expect(page.locator("#compare-period-hint")).to_contain_text("Common published quarters")
            expect(page.locator("#compare-result")).to_be_hidden()
            checks.append("Common quarter selector derives reviewed publisher periods before comparison")

            page.locator("#compare-period-preset").select_option("2025-Q4")
            expect(page.locator("#compare-period")).to_have_value("2025-Q4")
            page.locator("#compare-run").click()
            expect(page.locator("#compare-period-label")).to_contain_text("2025-Q4")
            expect(page.locator("#compare-coverage")).to_contain_text("Numeric values: 2/2")
            href = page.locator("#compare-export").get_attribute("href")
            qs = urllib.parse.parse_qs(urllib.parse.urlsplit(href).query)
            assert qs["period"] == ["2025-Q4"] and len(qs["digest"][0]) == 64
            with page.expect_download() as info:
                page.locator("#compare-export").click()
            records = list(csv.DictReader(io.StringIO(
                Path(info.value.path()).read_text(encoding="utf-8-sig"))))
            assert len(records) == 2
            assert all(r["period"] == "2025-Q4" and r["evidence_sha256"] == qs["digest"][0]
                       and r["export_verification"] == "matched_display" for r in records)
            expect(page.locator("#compare-export-status")).to_contain_text("displayed evidence")
            checks.append("Actual downloaded CSV carries resolved quarter, display SHA and match status")

            page.locator("#compare-export").evaluate(
                "el=>{let u=new URL(el.href);u.searchParams.set('digest','0'.repeat(64));el.href=u.toString()}")
            with page.expect_response(lambda r: "/api/compare-csv?" in r.url and r.status == 409):
                page.locator("#compare-export").click()
            expect(page.locator("#compare-export-status")).to_contain_text("Rerun")
            page.locator("#compare-run").click()
            expect(page.locator("#compare-export")).to_be_visible()
            expect(page.locator("#compare-export-status")).to_be_empty()
            checks.append("Stale display receipt produces genuine HTTP 409 and local retry explanation")

            page.locator("#compare-period").fill("2027-Q1")
            expect(page.locator("#compare-result")).to_be_hidden()
            expect(page.locator("#compare-export")).to_be_hidden()
            page.locator("#compare-run").click()
            expect(page.locator("#compare-period-label")).to_contain_text("2027-Q1")
            expect(page.locator("#compare-coverage")).to_contain_text("Numeric values: 0/2")
            expect(page.locator("#compare-coverage")).to_contain_text("No fallback")
            expect(page.locator("#compare-save")).to_be_disabled()
            page.locator("#compare-period-preset").select_option("")
            expect(page.locator("#compare-period")).to_have_value("")
            page.locator("#compare-run").click()
            expect(page.locator("#compare-period-label")).to_contain_text("2026-Q3")
            expect(page.locator("#compare-rows tr").filter(has_text="Waikato")).to_contain_text("6.3")
            href = page.locator("#compare-export").get_attribute("href")
            assert "period=2026-Q3" in href and "digest=" in href
            checks.append("Manual future quarter is explicitly unavailable and latest resolves safely")

            page.locator("#release").select_option(
                value="stats-bed-7d35955a17e17a6cbf14")
            expect(page.locator("#group option").filter(has_text="Territorial authority")).to_have_count(1)
            page.locator("#group").select_option("Territorial authority")
            page.locator("#metric").select_option("Filled jobs (workplace location based)")
            page.locator("#adjustment").select_option("Actual")
            page.locator('#compare-options input[value="BDCQ.SEE3999A"]').check()
            page.locator('#compare-options input[value="BDCQ.SEE3063A"]').check()
            expect(page.locator("#compare-period-preset")).to_be_enabled()
            page.locator("#compare-period-preset").select_option("2011-Q2")
            page.locator("#compare-run").click()
            expect(page.locator("#compare-coverage")).to_contain_text("Numeric values: 1/2")
            expect(page.locator("#compare-coverage")).to_contain_text("Published records: 2/2")
            expect(page.locator("#compare-coverage")).to_contain_text("missing or suppressed")
            expect(page.locator("#compare-rows tr").filter(has_text="Area Outside")).to_contain_text("Suppressed")
            expect(page.locator("#compare-rows tr").filter(has_text="Ashburton")).to_contain_text("12,605")
            with page.expect_download() as info:
                page.locator("#compare-export").click()
            rows = list(csv.DictReader(io.StringIO(
                Path(info.value.path()).read_text(encoding="utf-8-sig"))))
            missing_row = next(r for r in rows if r["series"] == "BDCQ.SEE3999A")
            assert missing_row["value"] == "" and missing_row["comparison_status"] == "partial"
            checks.append("Actual suppressed cell remains blank in evidence CSV; counts distinguish publication and numbers")

            with page.expect_download() as info:
                page.locator("#compare-export").click()
            page.locator("#lang").click()
            expect(page.locator("#compare-coverage")).to_contain_text("有数值: 1/2")
            expect(page.locator("#compare-coverage")).to_contain_text("部分来源数值缺失或保密")
            expect(page.locator("#compare-period-preset")).to_have_value("2011-Q2")
            expect(page.locator("#compare-export-status")).to_contain_text("当前显示的证据")
            page.set_viewport_size({"width": 390, "height": 844})
            page.locator("#compare-period-preset").focus()
            expect(page.locator("#compare-period-preset")).to_be_focused()
            assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
            (ROOT / "artifacts").mkdir(exist_ok=True)
            page.locator("section[aria-labelledby='compare-title']").screenshot(
                path=str(ROOT / "artifacts/phase8-comparison-zh-mobile.png"))
            checks.append("Language switch preserves exact selected period and coverage; mobile keyboard focus and no overflow")

            page.set_viewport_size({"width": 1280, "height": 900})
            page.locator("#lang").click()
            page.locator("section[aria-labelledby='compare-title']").screenshot(
                path=str(ROOT / "artifacts/phase8-comparison-en-desktop.png"))
            assert not errors and not outside, (errors, outside)
            checks.append("No browser errors or external browser network requests")
            browser.close()
    finally:
        server.shutdown()
        server.server_close()
        thread.join()

report = {"passed": len(checks), "checks": checks, "page_errors": errors,
          "outside_requests": outside}
print(json.dumps(report, ensure_ascii=False, indent=2))
(ROOT / "artifacts/phase8-comparison-browser.json").write_text(
    json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
