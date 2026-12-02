"""Fetch a pinned, authorized public HTTPS dataset into the local cache."""

import argparse
from hashlib import file_digest
import json
import os
from pathlib import Path
import re
import shutil
import sys
from urllib.error import URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from evidence import ROOT, utc, write_json

PUBLIC_HOSTS = {"csr.lanl.gov", "raw.githubusercontent.com", "media.githubusercontent.com", "github.com"}


def validate_url(url):
    parts = urlsplit(url)
    if (parts.scheme != "https" or parts.hostname not in PUBLIC_HOSTS or parts.username
            or parts.password or parts.port not in (None, 443)):
        raise ValueError("expected an approved public HTTPS download URL")


def fetch(entry, cache, limit, resume, dry_run, opener=urlopen):
    name, size, checksum, url = (entry[key] for key in ("file", "bytes", "expected_sha256", "url"))
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,99}", name) or ".." in name:
        raise ValueError("unsafe dataset file name")
    validate_url(url)
    if type(size) is not int or not 0 < size <= limit:
        raise ValueError("dataset size unknown or above download cap")
    if not isinstance(checksum, str) or not re.fullmatch(r"[a-f0-9]{64}", checksum):
        raise ValueError("dataset has no pinned SHA256")
    if not entry.get("license") or not entry.get("version"):
        raise ValueError("dataset license and version are required")
    if dry_run:
        print(json.dumps({"url": url, "bytes": size, "sha256": checksum, "status": "NOT_RUN"}))
        return
    cache.mkdir(parents=True, exist_ok=True)
    target = cache / name
    part = cache / (name + ".part")
    is_indirect = lambda path: path.is_symlink() or (path.exists() and not path.is_file())
    if is_indirect(part) or is_indirect(target) or cache.is_symlink():
        raise ValueError("unexpected dataset cache link or file type")
    if target.exists():
        with target.open("rb") as stream:
            if target.stat().st_size != size or file_digest(stream, "sha256").hexdigest() != checksum:
                raise ValueError("existing dataset disagrees with pinned size or checksum")
        print(json.dumps({"status": "PASS", "bytes": size, "sha256": checksum, "reused": True}))
        return
    completed = part.stat().st_size if part.exists() else 0
    if part.exists() and not resume:
        raise ValueError("partial file already exists; use --resume")
    if completed > size or shutil.disk_usage(cache).free < size - completed:
        raise ValueError("partial file too large or insufficient disk")
    if completed < size:
        headers = {"Range": f"bytes={completed}-"} if completed else {}
        # Check redirects before urllib sends requests to a new host.
        from urllib.request import HTTPRedirectHandler, build_opener
        class PublicRedirect(HTTPRedirectHandler):
            def redirect_request(self, request, fp, code, message, headers, newurl):
                validate_url(newurl)
                return super().redirect_request(request, fp, code, message, headers, newurl)
        if opener is urlopen:
            opener = build_opener(PublicRedirect).open
        with opener(Request(url, headers=headers), timeout=30) as response:
            validate_url(response.geturl())
            if completed and (response.status != 206 or response.headers.get("Content-Range") !=
                              f"bytes {completed}-{size-1}/{size}"):
                raise ValueError("server did not return the exact remaining byte range")
            with part.open("ab" if part.exists() else "xb") as stream:
                remaining = size - completed
                while chunk := response.read(min(1 << 20, remaining + 1)):
                    if len(chunk) > remaining:
                        raise ValueError("download exceeds pinned size")
                    stream.write(chunk)
                    remaining -= len(chunk)
                if remaining:
                    raise ValueError("download ended early; partial retained")
    with part.open("rb") as stream:
        actual = file_digest(stream, "sha256").hexdigest()
    if actual != checksum:
        raise ValueError("dataset checksum mismatch; partial retained for diagnosis")
    if os.name == "nt":
        part.rename(target)
    else:
        target.hardlink_to(part)
        part.unlink()
    receipt = dict(entry, computed_sha256=actual, retrieved_at=utc().isoformat())
    write_json(target.with_suffix(target.suffix + ".receipt.json"), receipt)
    print(json.dumps(receipt))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--max-bytes", type=int, default=5 << 30)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()
    try:
        entry = json.loads(args.manifest.read_text(encoding="utf-8"))
        fetch(entry, ROOT / "datasets" / "cache", args.max_bytes, args.resume, args.dry_run)
    except (KeyError, ValueError, URLError, OSError) as exc:
        print(f"Blocked: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
