"""Check the public registry packages in Cargo.lock against OSV advisories."""

import json
import tomllib
from urllib.request import Request, urlopen

from evidence import ROOT


def main():
    lock = tomllib.loads((ROOT / "Cargo.lock").read_text(encoding="utf-8"))
    queries = []
    for package in lock["package"]:
        source = package.get("source")
        if source is None:
            continue
        if source != "registry+https://github.com/rust-lang/crates.io-index":
            raise ValueError("unsupported non-crates.io dependency source")
        queries.append({"package": {"ecosystem": "crates.io", "name": package["name"]},
                        "version": package["version"]})
    findings = []
    pending = queries
    while pending:
        request = Request("https://api.osv.dev/v1/querybatch", method="POST",
                          data=json.dumps({"queries": pending}).encode(),
                          headers={"Content-Type": "application/json"})
        with urlopen(request, timeout=30) as response:
            report = json.load(response)
        next_page = []
        for query, result in zip(pending, report["results"], strict=True):
            if result.get("vulns"):
                findings.extend(dict(query, advisory=advisory) for advisory in result["vulns"])
            if result.get("next_page_token"):
                next_page.append(dict(query, page_token=result["next_page_token"]))
        pending = next_page
    print(json.dumps({"database": "OSV", "packages": len(queries), "findings": findings}, indent=2))
    return int(bool(findings))


if __name__ == "__main__":
    raise SystemExit(main())
