"""Cache a fixed, bounded sample of public SigmaHQ Security rules for validation."""

import hashlib
import json
from pathlib import Path
from urllib.request import Request, urlopen

from evidence import ROOT


def get(url, limit=4 << 20):
    with urlopen(Request(url, headers={"User-Agent": "LogRation-validation"}), timeout=30) as response:
        data = response.read(limit + 1)
    if len(data) > limit:
        raise ValueError("upstream response exceeded byte limit")
    return data


def main():
    destination = ROOT / "datasets/cache/sigma-public"
    manifest_path = destination / "manifest.json"
    if manifest_path.exists():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        for entry in manifest["files"]:
            assert hashlib.sha256((destination / entry["file"]).read_bytes()).hexdigest() == entry["sha256"]
        print(json.dumps(manifest))
        return
    pinned = ROOT / "rules/public/manifest.json"
    if pinned.exists():
        manifest = json.loads(pinned.read_text(encoding="utf-8"))
        destination.mkdir(parents=True, exist_ok=False)
        for entry in manifest["files"]:
            name = entry["file"]
            url = entry["url"]
            if Path(name).name != name or ".." in name or not url.startswith(
                f"https://raw.githubusercontent.com/SigmaHQ/sigma/{manifest['commit']}/"
            ):
                raise ValueError("invalid pinned rule path or URL")
            content = get(url, 512 << 10)
            if len(content) != entry["bytes"] or hashlib.sha256(content).hexdigest() != entry["sha256"]:
                raise ValueError("pinned public rule checksum mismatch")
            (destination / name).write_bytes(content)
        manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(manifest))
        return
    commit = json.loads(get("https://api.github.com/repos/SigmaHQ/sigma/commits/master"))["sha"]
    tree = json.loads(get(f"https://api.github.com/repos/SigmaHQ/sigma/git/trees/{commit}?recursive=1", 8 << 20))
    if tree.get("truncated"):
        raise ValueError("upstream tree was truncated")
    paths = sorted(entry["path"] for entry in tree["tree"] if entry["type"] == "blob")
    rules = [path for path in paths if path.startswith("rules/windows/builtin/security/") and path.endswith(".yml")][:20]
    licenses = [path for path in paths if "/" not in path and "license" in path.lower()]
    if len(rules) != 20 or not licenses:
        raise ValueError("expected 20 Security rules and upstream license documents")
    destination.mkdir(parents=True, exist_ok=False)
    entries = []
    for path in rules + licenses:
        url = f"https://raw.githubusercontent.com/SigmaHQ/sigma/{commit}/{path}"
        content = get(url, 512 << 10)
        name = Path(path).name
        (destination / name).write_bytes(content)
        entries.append({"path": path, "file": name, "url": url, "bytes": len(content),
                        "sha256": hashlib.sha256(content).hexdigest(), "kind": "rule" if path in rules else "license"})
    manifest = {"repository": "https://github.com/SigmaHQ/sigma", "commit": commit,
                "selection": "first 20 lexical paths in rules/windows/builtin/security; no support filtering",
                "files": entries}
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(manifest))


if __name__ == "__main__":
    main()
