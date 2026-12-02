"""Drive the real local Studio in installed Edge with actual CLI-produced runs."""

import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
from datetime import datetime, timezone

from playwright.sync_api import expect, sync_playwright
from evidence import ROOT


def main():
    binary = ROOT / "target/debug" / ("logration.exe" if os.name == "nt" else "logration")
    work = Path(tempfile.mkdtemp(prefix="browser-e2e-", dir=ROOT / "build"))
    server = subprocess.Popen([binary, "serve", "--port", "0", "--state", work / "state"],
        cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    endpoint = server.stdout.readline().strip()
    if not endpoint.startswith("http://127.0.0.1:"):
        server.terminate()
        raise RuntimeError("local server failed to bind")
    checks = []
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(channel="msedge", headless=True)
            page = browser.new_page(viewport={"width": 1440, "height": 1000})
            page.set_default_timeout(15000)
            page.goto(endpoint)
            expect(page.get_by_text("Synthetic demo", exact=True)).to_be_visible()
            expect(page.get_by_role("button", name="Run replay", exact=True)).to_be_enabled()
            checks.append("real catalog loads")

            page.get_by_role("button", name="Hardware", exact=True).click()
            expect(page.get_by_text("FPGA status · blocked", exact=True)).to_be_visible()
            checks.append("unavailable hardware is blocked")
            archived = page.request.get(endpoint + "/api/health").json()["archived_fpga"]
            expect(page.get_by_role("heading", name="Archived FPGA measurements", exact=True)).to_be_visible()
            expect(page.get_by_text(archived["build_id"], exact=True)).to_be_visible()
            expect(page.get_by_text(archived["evidence_id"], exact=True)).to_be_visible()
            archived_throughput = round(archived["events_per_second"])
            expect(page.get_by_text(f"{archived_throughput:,} events/s", exact=True)).to_be_visible()
            checks.append("archived board throughput and build agree with API while live FPGA is blocked")
            page.get_by_role("button", name="Dataset & rules", exact=True).click()
            page.get_by_label("File", exact=True).set_input_files({"name": "bad.jsonl", "mimeType": "text/plain", "buffer": b"invalid\n"})
            page.get_by_role("button", name="Import", exact=True).click()
            expect(page.get_by_role("alert")).to_contain_text("rejected")
            checks.append("invalid import rejected")
            page.get_by_label("File", exact=True).set_input_files(ROOT / "datasets/fixtures/synthetic/windows.jsonl")
            with page.expect_response(lambda response: "/api/datasets/import/" in response.url and response.status == 200) as imported:
                page.get_by_role("button", name="Import", exact=True).click()
            expect(page.get_by_text("Local dataset", exact=True)).to_be_visible()
            dataset_id = page.get_by_label("Dataset", exact=True).input_value()
            assert dataset_id.startswith("local-")
            checks.append("local fixture import and provenance")
            page.get_by_role("checkbox", name="two_failed_logons", exact=True).uncheck()
            invalid = page.request.post(endpoint + "/api/replays", data={
                "dataset": dataset_id, "rules": "demo", "rule_ids": ["unconfigured"], "policies": [],
            })
            assert invalid.status == 400
            checks.append("unconfigured rule is explicitly rejected")

            page.get_by_role("button", name="Replay", exact=True).click()
            page.get_by_label("Drop failed Windows logons").check()
            with page.expect_response(lambda response: response.url.endswith("/api/replays") and response.status == 200) as created:
                page.get_by_role("button", name="Run replay", exact=True).click()
            expect(page.get_by_role("heading", name="Detection impact", exact=True)).to_be_visible()
            run_id = page.locator(".notice code").inner_text()
            impact = page.request.get(endpoint + f"/api/runs/{run_id}/export").json()
            row = impact["impacts"]["policies"][1]["impact"]
            assert set(impact["impacts"]["policies"][1]["per_rule"]) == {"failed_logon"}
            expect(page.get_by_role("rowheader", name="two_failed_logons", exact=True)).to_have_count(0)
            checks.append("selected rule set is used by the real replay")
            expect(page.locator(".metrics > div").nth(0).locator("strong")).to_have_text(str(row["baseline"]))
            expect(page.locator(".metrics > div").nth(2).locator("strong")).to_have_text(str(len(row["lost"])))
            assert row["lost"]
            checks.append("UI counts match real run API")
            timeline = page.get_by_role("region", name="Alert timeline", exact=True)
            expect(timeline.get_by_text("No alerts match this selection.")).to_be_visible()
            timeline_url = endpoint + f"/api/runs/{run_id}/alerts"
            query = {"policy": "keep_all", "rule": "failed_logon", "limit": "1"}
            first = page.request.get(timeline_url, params=query).json()
            next_page = page.request.get(timeline_url, params={**query, "offset": "1"}).json()
            assert first["next_offset"] == 1 and len(first["items"]) == len(next_page["items"]) == 1
            assert first["items"][0]["trigger_ts_ms"] > 0
            assert first["items"][0]["alert"]["key"] != next_page["items"][0]["alert"]["key"]
            assert page.request.get(timeline_url, params={**query, "limit": "101"}).status == 400
            timeline.get_by_role("checkbox", name="Show baseline alerts", exact=True).check()
            expect(timeline.get_by_role("row").nth(1).get_by_role("cell").nth(0)).to_have_text(
                datetime.fromtimestamp(first["items"][0]["trigger_ts_ms"] / 1000,
                    timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z"))
            checks.append("real alert timeline, rule filter, UTC time and API pagination")
            page.locator(".lost button").first.click()
            page.get_by_role("button", name="Minimize witness", exact=True).click()
            expect(page.get_by_role("link", name="Download witness", exact=True)).to_be_visible()
            page.get_by_text("Show local witness event fields", exact=True).click()
            expect(page.get_by_text("logon_failed", exact=False).first).to_be_visible()
            expect(page.get_by_text('"Counter": 18446744073709551615', exact=False)).to_be_visible()
            with page.expect_download() as download:
                page.get_by_role("link", name="Download witness", exact=True).click()
            witness = work / "witness.json"
            download.value.save_as(witness)
            reproduced = subprocess.check_output([binary, "reproduce", "--witness", witness], cwd=ROOT)
            assert json.loads(reproduced)["reproduced"]
            checks.append("UI witness downloads and reproduces")
            page.context.grant_permissions(["clipboard-read", "clipboard-write"], origin=endpoint)
            page.get_by_role("button", name="Copy replay command", exact=True).click()
            expect(page.get_by_text("Replay command copied.", exact=True)).to_be_visible()
            assert page.evaluate("navigator.clipboard.readText()") == "logration reproduce --witness witness.json"
            checks.append("witness command copied to the browser clipboard")
            with page.expect_download() as download:
                page.get_by_role("link", name="CSV", exact=True).click()
            export = work / "export.csv"
            download.value.save_as(export)
            assert '"candidate"' in export.read_text(encoding="utf-8")
            checks.append("real CSV export")
            screenshot = work / "impact.png"
            page.screenshot(path=screenshot, full_page=True)

            page.get_by_role("button", name="Hardware", exact=True).click()
            profile = page.request.get(endpoint + f"/api/runs/{run_id}/profile").json()
            catalog = page.request.get(endpoint + "/api/datasets").json()
            actual_dataset = next(item for item in catalog["items"] if item["id"] == dataset_id)
            assert profile["events"] == actual_dataset["records"] > 0 and profile["wall_ns"] > 0
            throughput = round(profile["events"] * 1_000_000_000 / profile["wall_ns"])
            expect(page.get_by_text(f"{throughput:,} events/s", exact=True)).to_be_visible()
            checks.append("hardware screen shows measured CPU throughput from the real run")

            page.get_by_role("button", name="Optimizer", exact=True).click()
            page.get_by_label("Maximum hot bytes", exact=True).fill("0")
            page.get_by_role("button", name="Find policies", exact=True).click()
            expect(page.get_by_text("No feasible policy in the evaluated set.", exact=True)).to_be_visible()
            checks.append("infeasible optimizer outcome")
            page.get_by_label("Minimum retention (%)", exact=True).fill("101")
            expect(page.get_by_role("button", name="Find policies", exact=True)).to_be_disabled()
            checks.append("invalid retention budget disabled")

            page.get_by_role("button", name="Dataset & rules", exact=True).click()
            zero = b'{"Channel":"Security","EventID":4634,"Computer":"fixture","TimeCreated":"2024-01-01T00:00:00Z"}\n'
            page.get_by_label("File", exact=True).set_input_files({"name":"zero.jsonl", "mimeType":"text/plain", "buffer":zero})
            with page.expect_response(lambda response: "/api/datasets/import/" in response.url and response.status == 200):
                page.get_by_role("button", name="Import", exact=True).click()
            page.get_by_role("button", name="Replay", exact=True).click()
            page.get_by_role("button", name="Run replay", exact=True).click()
            expect(page.get_by_role("heading", name="Detection impact", exact=True)).to_be_visible()
            expect(page.locator(".metrics > div").nth(1).locator("strong")).to_have_text("N/A")
            checks.append("zero-baseline UI displays N/A")

            def expand_search(route):
                body = route.request.post_data_json
                body["search"].update(actions=[{"type":"remove_field", "value":f"fields.optional_{i}"}
                    for i in range(12)], max_evaluations=4096)
                route.continue_(post_data=json.dumps(body))

            page.route("**/api/optimizations", expand_search)
            page.get_by_role("button", name="Optimizer", exact=True).click()
            page.get_by_label("Minimum retention (%)", exact=True).fill("100")
            page.get_by_role("button", name="Find policies", exact=True).click()
            cancel = page.get_by_role("button", name="Cancel job", exact=True)
            expect(cancel).to_be_enabled()
            canceled_id = page.locator(".notice code").inner_text()
            cancel.click()
            expect(page.locator(".notice")).to_contain_text("canceled")
            assert page.request.get(endpoint + f"/api/runs/{canceled_id}/export").status == 404
            checks.append("browser cancels a real optimization without exposing a partial run")
            browser.close()
        print(json.dumps({"checks": checks, "passed": len(checks), "run_id": run_id,
            "browser": "installed Edge headless", "artifacts": work.relative_to(ROOT).as_posix(),
            "screenshot_sha256": hashlib.sha256(screenshot.read_bytes()).hexdigest()}))
    finally:
        server.terminate()
        server.communicate(timeout=20)


if __name__ == "__main__":
    main()
