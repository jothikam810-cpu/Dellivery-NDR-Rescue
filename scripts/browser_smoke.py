#!/usr/bin/env python3
"""Read-only browser E2E against the running local NDR React app.

No live TMS calls, customer actions, screenshots, traces, or secret output.
Run from the existing checkout with its virtual environment.
"""
from pathlib import Path
import os
import re
import subprocess
import sys
from urllib.parse import urlsplit, parse_qs

from dotenv import dotenv_values
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8000"


def browser_checks(token, executable=None):
    with sync_playwright() as p:
        options = {"headless": True}
        if executable:
            options["executable_path"] = executable
        try:
            browser = p.chromium.launch(**options)
        except Exception as exc:
            if executable or sys.platform != "win32" or "Executable doesn't exist" not in str(exc):
                raise
            browser = p.chromium.launch(channel="msedge", headless=True)
        try:
            context = browser.new_context(service_workers="block")
            page = context.new_page()
            page.set_default_timeout(15000)
            errors = []
            page.on("pageerror", lambda error: errors.append(type(error).__name__))

            def read_only(route):
                parsed = urlsplit(route.request.url)
                allowed = (
                    parsed.scheme == "http" and parsed.netloc == "127.0.0.1:8000"
                    and route.request.method == "GET"
                    and (
                        parsed.path in ("/ui/", "/healthz", "/api/cases", "/api/metrics", "/api/jobs")
                        or parsed.path.startswith("/ui/assets/")
                        or re.fullmatch(r"/api/cases/[^/]+", parsed.path)
                    )
                )
                if allowed:
                    route.continue_()
                else:
                    route.abort()

            context.route("**/*", read_only)
            response = page.goto(BASE + "/ui/", wait_until="domcontentloaded")
            assert response and response.ok, "UI did not return HTTP 200"
            page.get_by_role("heading", name="Dellivery NDR Rescue").wait_for()
            page.get_by_label("Operator token").fill(token)
            rows = page.get_by_role("table").filter(has=page.get_by_role("columnheader", name="AWB", exact=True)).locator("tbody tr")
            with page.expect_response(lambda r: urlsplit(r.url).path == "/api/cases" and r.request.method == "GET") as result:
                page.get_by_role("button", name="Refresh", exact=True).click()
            assert result.value.ok, "Queue request failed"
            items = result.value.json()
            assert isinstance(items, list) and len(items) >= 2, "Need at least two imported cases"
            rows.first.wait_for()
            page.get_by_text("Outreach SLA & evidence", exact=True).wait_for()
            first = items[0]["ndr_id"]
            page.get_by_text(first, exact=True).first.wait_for()
            print("PASS: authenticated React queue and SLA metrics rendered", flush=True)

            if len(items) == 50:
                print("CHECK: next page request", flush=True)
                with page.expect_response(lambda r: urlsplit(r.url).path == "/api/cases" and r.request.method == "GET" and parse_qs(urlsplit(r.url).query).get("offset") == ["50"]) as second:
                    page.get_by_role("button", name="Next", exact=True).click()
                assert second.value.ok, "Page two request failed"
                second_items = second.value.json()
                assert second_items and second_items[0]["ndr_id"] != first, "Pagination repeated page one"
                print("CHECK: second page records rendered", flush=True)
                second_id = second_items[0]["ndr_id"]
                rows.filter(has=page.get_by_text(second_id, exact=True)).first.wait_for()
                assert rows.filter(has=page.get_by_text(first, exact=True)).count() == 0, "Page one record still rendered on page two"
                print("CHECK: previous page request", flush=True)
                with page.expect_response(lambda r: urlsplit(r.url).path == "/api/cases" and r.request.method == "GET" and parse_qs(urlsplit(r.url).query).get("offset") == ["0"]) as previous:
                    page.get_by_role("button", name="Previous", exact=True).click()
                assert previous.value.ok, "Previous page request failed"
                previous_items = previous.value.json()
                assert previous_items and previous_items[0]["ndr_id"] == first, "Previous page did not return the original first case"
                print("CHECK: original page records rendered", flush=True)
                rows.filter(has=page.get_by_text(first, exact=True)).first.wait_for()
                assert rows.filter(has=page.get_by_text(second_id, exact=True)).count() == 0, "Page two record still rendered on page one"
                print("PASS: next and previous pagination", flush=True)
            else:
                raise AssertionError("Imported queue must expose a full first page for pagination verification")

            print("CHECK: search by NDR identifier", flush=True)
            page.get_by_label("NDR / AWB").fill(first)
            with page.expect_response(lambda r: "/api/cases?" in r.url and "search=" in r.url) as filtered:
                page.get_by_role("button", name="Apply", exact=True).click()
            assert filtered.value.ok, "Search failed"
            data = filtered.value.json()
            assert any(x["ndr_id"] == first for x in data), "Search excluded the requested case"
            row = rows.filter(has=page.get_by_text(first, exact=True))
            row.first.wait_for()
            print("CHECK: case details request and panels", flush=True)
            with page.expect_response(lambda r: urlsplit(r.url).path.startswith("/api/cases/")) as detail:
                row.first.get_by_role("button", name="View", exact=True).click()
            assert detail.value.ok and detail.value.json()["case"]["ndr_id"] == first, "Incorrect case details"
            page.get_by_role("heading", name="Customer conversation · simulated").wait_for()
            page.get_by_role("heading", name="Shipment timeline").wait_for()
            page.get_by_text("Audit trail", exact=True).wait_for()
            assert not errors, "Uncaught JavaScript error(s)"
            print("PASS: search, conversation view, timeline and audit panel", flush=True)
            print("PASS: zero browser mutation requests permitted", flush=True)
        finally:
            browser.close()


def git(*args):
    subprocess.run(["git", *args], check=True)


def main():
    if not Path("backend/app/main.py").is_file() or not Path("frontend/react/dist/index.html").is_file():
        raise SystemExit("Run from the built Dellivery-NDR-Rescue checkout.")
    config = dotenv_values(".env")
    token = os.environ.get("OPS_API_TOKEN") or config.get("OPS_API_TOKEN")
    if not token:
        raise SystemExit("Operator token is not configured. No changes made.")
    try:
        browser_checks(token, os.environ.get("NDR_CHROMIUM_EXECUTABLE"))
    except Exception as exc:
        # Browser exceptions can include selectors containing local identifiers.
        print("FAIL: browser check did not complete (" + type(exc).__name__ + "). No files changed.")
        if "Executable doesn't exist" in str(exc):
            print("Install Chromium: .\\.venv\\Scripts\\python.exe -m playwright install chromium")
        elif "ERR_CONNECTION_REFUSED" in str(exc):
            print("Start the existing FastAPI server on 127.0.0.1:8000.")
        else:
            print("Check that the running application is the current React build and the token matches.")
        return 1
    if subprocess.run(["git","diff","--quiet"]).returncode or subprocess.run(["git","diff","--cached","--quiet"]).returncode:
        raise SystemExit("Browser E2E passed; tracked changes exist, not committing.")
    subprocess.run([sys.executable, "-m", "pytest", "-q"], check=True)
    path = Path("scripts/browser_smoke.py")
    evidence = Path("reports/browser-verification.md")
    if path.exists() or evidence.exists():
        print("PASS: existing browser verification script/report preserved.")
        return 0
    paths = [path, evidence, Path("HANDOFF.md"), Path("PROGRESS.md")]
    backups = {x: x.read_bytes() if x.exists() else None for x in paths}
    committed = False
    try:
        baseline = subprocess.check_output(["git","rev-parse","--short","HEAD"], text=True).strip()
        path.parent.mkdir(exist_ok=True)
        path.write_bytes(Path(__file__).read_bytes())
        evidence.parent.mkdir(exist_ok=True)
        note = ("\n\n## Read-only browser verification\n"
                f"- Baseline: `{baseline}`. Chromium verified authenticated React queue, SLA metrics, "
                "two-page navigation, case search, conversation detail, timeline and audit panels.\n"
                "- Checkpoints 064–067, 074–076, 099: additional read-only browser evidence. "
                "No browser customer replies, takeover, live TMS writes or shipment outcome verification.\n")
        evidence.write_bytes(("# Browser E2E evidence"+note).encode("utf-8"))
        for doc in paths[2:]:
            doc.write_bytes((doc.read_text(encoding="utf-8-sig").rstrip()+note).encode("utf-8"))
        git("add","--",*[str(x) for x in paths])
        git("diff","--cached","--check")
        git("commit","-m","test(ui): verify imported queue and read-only operator browser journey")
        committed = True
        git("--no-pager","log","-1","--oneline")
    finally:
        if not committed:
            subprocess.run(["git","restore","--staged","--",*[str(x) for x in paths]])
            for x,data in backups.items():
                if data is None: x.unlink(missing_ok=True)
                else: x.write_bytes(data)
    print("BATCH PASSED AND COMMITTED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
