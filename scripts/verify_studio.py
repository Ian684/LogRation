"""Exercise the local HTTP and CLI integration with a fresh Studio state."""

import json
import os
from pathlib import Path
import subprocess
import tempfile
import time
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from evidence import ROOT


def run():
    subprocess.run(["cargo", "build", "--workspace", "--locked", "--offline"], cwd=ROOT, check=True)
    binary = ROOT / "target/debug" / ("logration.exe" if os.name == "nt" else "logration")
    with tempfile.TemporaryDirectory(prefix="studio-e2e-", dir=ROOT/"build") as temp:
        server = subprocess.Popen([binary, "serve", "--port", "0", "--state", temp], cwd=ROOT,
                                  stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        try:
            endpoint = server.stdout.readline().strip()
            assert endpoint.startswith("http://127.0.0.1:"), (endpoint, server.poll())

            def http(path, payload=None, status=200, method=None, headers=None):
                sent = {"content-type": "application/json", **(headers or {})}
                body = json.dumps(payload).encode() if payload is not None else None
                request = Request(endpoint + path, data=body, headers=sent, method=method)
                try:
                    response = urlopen(request, timeout=12)
                except HTTPError as exc:
                    response = exc
                with response:
                    if response.status != status:
                        raise AssertionError((path, response.status, status, response.read().decode(errors="replace")))
                    wire = response.read()
                    return json.loads(wire) if response.headers.get_content_type() == "application/json" else wire.decode("utf-8")

            def finish(job, outcomes=("completed",)):
                for _ in range(200):
                    result = http("/api/jobs/" + job["id"])
                    if result["status"] != "running":
                        assert result["status"] in outcomes, result
                        return result["id"]
                    time.sleep(0.035)
                raise RuntimeError("job did not reach a terminal state")

            base = {"dataset": "synthetic", "rules": "demo"}
            health = http("/api/health")
            assert health["fpga"] == "blocked"
            archive = health["archived_fpga"]
            results = ROOT / "evidence/runs" / archive["evidence_id"] / "stdout.log"
            measured = json.loads(results.read_text(encoding="utf-8"))
            cell, = [row for row in measured["results"]
                     if row["case"] == "synthetic-uniform-1000000-p32" and row["boundary"] == "prepared_wire"]
            assert archive["build_id"] == measured["build_id"]
            assert archive["samples"] == cell["measurements"]
            assert archive["p50_ns"] == cell["timings"]["fpga"]["median_ns"]
            assert archive["p95_ns"] == cell["timings"]["fpga"]["p95_ns"]
            assert archive["events_per_second"] == cell["timings"]["fpga"]["events_per_second"]
            print("PASS live FPGA block and archived FPGA measurements match the physical evidence")
            assert http("/api/datasets")["items"][0]["records"] == 40
            assert len(http("/api/rules")["items"][0]["rules"]) == 2
            html = http("/")
            assert "LogRation Studio" in html
            import re
            assets = re.findall(r'(?:src|href)="(/assets/[^"]+)"', html)
            assert len(assets) >= 2 and all(http(asset) for asset in assets)
            print("PASS catalog, rules and built Studio assets")

            policy = {"schema_version": 1, "policy_id": "drop-failures",
                      "filters": [{"action":"drop","when":{"eq":["event_type","logon_failed"]}}]}
            run_id = finish(http("/api/replays", {**base,"policies":[policy]}))
            impact = http(f"/api/runs/{run_id}/impacts")
            assert impact["run"]["run_id"] == run_id
            candidate = impact["policies"][1]["impact"]
            assert candidate["lost"] and candidate["retained"] == 0 and candidate["new"] == []
            output = http(f"/api/runs/{run_id}/export")
            assert output["impacts"] == impact and output["cost"]["policies"][1]["kept_events"] < 40
            print(f"PASS replay run {run_id}, persisted keys and matching export; lost={len(candidate['lost'])}")

            witness = http(f"/api/runs/{run_id}/witnesses", {"policy_id":"drop-failures","key":candidate["lost"][0]})
            downloaded = http(f"/api/runs/{run_id}/witnesses/{witness['id']}")
            assert downloaded == witness["witness"] and downloaded["one_minimal"]
            path = Path(temp) / "copied-witness.json"
            path.write_text(json.dumps(downloaded), encoding="utf-8")
            reproduced = subprocess.run([binary, "reproduce", "--witness", path], cwd=ROOT, check=True,
                                        capture_output=True, text=True)
            assert json.loads(reproduced.stdout)["reproduced"]
            print("PASS witness API, persisted read and CLI reproduction")

            config = {"actions":[{"type":"remove_field","value":"fields.IpAddress"}],
                      "min_retention_bps":10000,"max_evaluations":8,"timeout_ms":10000}
            found = finish(http("/api/optimizations", {**base,"search":config}))
            assert http(f"/api/runs/{found}/export")["result"]["optimum_proven"]
            print(f"PASS exact optimization run {found}")

            conflict = finish(http("/api/optimizations", {**base,"search":{**config,"max_hot_bytes":0}}))
            assert http(f"/api/runs/{conflict}/export")["result"]["outcome"] == "proved_infeasible"
            print("PASS optimizer infeasible state")

            http("/api/replays", {**base,"dataset":"../private","policies":[policy]}, status=400)
            http("/api/replays", {**base,"policies":[policy],"backend":"fpga"}, status=409)
            http("/api/health", status=403, headers={"Host":"external.example"})
            http("/api/replays", {**base,"policies":[policy]}, status=403,
                 headers={"Origin":"https://external.example"})
            print("PASS invalid dataset, unavailable FPGA, remote Host and cross-origin negative cases")

            long = {**config, "actions":[{"type":"remove_field","value":f"fields.optional_{i}"} for i in range(12)],
                    "max_evaluations":4096}
            job = http("/api/optimizations", {**base,"search":long})
            http("/api/jobs/" + job["id"], method="DELETE")
            canceled = finish(job, ("canceled",))
            http(f"/api/runs/{canceled}/export", status=404)
            print("PASS cancellation discards API visibility of partial output")
        finally:
            server.terminate()
            _, diagnostic = server.communicate(timeout=20)
            if diagnostic:
                print(diagnostic)


if __name__ == "__main__":
    run()
