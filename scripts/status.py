"""Display the on-disk handoff."""

from evidence import ROOT


def show():
    print((ROOT / "STATUS.md").read_text(encoding="utf-8").rstrip())
