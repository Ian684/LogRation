"""Check that the registered P01 evidence and requirement documents remain present."""

from pathlib import Path
import re

from evidence import ROOT


def check():
    related = (ROOT / "RELATED_WORK.md").read_text(encoding="utf-8")
    references = dict(re.findall(r"^\[([^\]]+)\]: (https://\S+)$", related, re.M))
    matrix = [line.split("|")[1:-1] for line in related.splitlines() if line.startswith("| [")]
    statuses = {"yes", "no", "partial", "unknown"}
    if len(matrix) < 6:
        raise ValueError("Fewer than six sourced comparison rows")
    for cells in matrix:
        if len(cells) != 12 or any(
            result.strip() not in statuses for cell in cells[1:] for result in cell.split("/")
        ):
            raise ValueError(f"Invalid matrix row {cells}")
        labels = re.findall(r"\]\[([^\]]+)\]", cells[0])
        if not labels or set(labels) - references.keys():
            raise ValueError(f"Missing primary reference in {cells[0]}")
    specs = ROOT / "docs" / "spec"
    for name in ("PRODUCT", "SEMANTICS", "ACCEPTANCE", "THREAT_MODEL", "BENCHMARK"):
        if not (specs / f"{name}.md").read_text(encoding="utf-8").strip():
            raise ValueError(f"Empty {name} specification")
    registered = (specs / "ACCEPTANCE.md").read_text(encoding="utf-8")
    if set(re.findall(r"\bH[1-4]\b", registered)) != {"H1", "H2", "H3", "H4"}:
        raise ValueError("Incomplete hypothesis registration")
    print(f"{len(matrix)} primary-source comparison rows, {len(references)} links, five specifications, four hypotheses")
    print("Primary-source checks are documented in RELATED_WORK.md. No live HTTP checks were performed by this script.")


if __name__ == "__main__":
    check()
