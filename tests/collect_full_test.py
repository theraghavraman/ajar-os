#!/usr/bin/env python3
"""Builds FULL-TEST.md from the test-results-* branches.

Each automatic test publishes its README (a table of checks) to a branch.
This reads them all, counts the checks, and lists every check that didn't
pass, with the commit and run each result came from.

Usage: python3 tests/collect_full_test.py > FULL-TEST.md
"""
import re
import subprocess
import sys

# (branch, what the spec asks, short name)
SECTIONS = [
    ("Boot every desktop image in a virtual machine, log in and save a screenshot", [
        ("test-results-phase4-" + d, d) for d in
        ("kde", "gnome", "cosmic", "cinnamon", "xfce", "mate", "budgie", "lxqt", "lxde",
         "enlightenment", "sway", "i3", "niri", "miracle")] + [
        ("test-results-phase6-nvidia-kde", "KDE with NVIDIA driver"),
        ("test-results-phase6-nvidia-gnome", "GNOME with NVIDIA driver")]),
    ("Run Windows programs, install packages from other Linux systems, open every file type",
     [("test-results-phase2", "Windows apps, Universal Installer, file types")]),
    ("Mount every filesystem", [("test-results-phase3-disks", "Disks and filesystems")]),
    ("Switch desktop and theme, then undo both", [
        ("test-results-phase4-switch-r2", "Desktop switch and undo (round 2)"),
        ("test-results-phase4-switch-r3", "Desktop switch and undo (round 3)"),
        ("test-results-phase5-kde", "Themes on KDE"),
        ("test-results-phase5-gnome", "Themes on GNOME"),
        ("test-results-phase5-switch", "Switch theme and desktop, then undo both")]),
    ("USB stick, install, update and roll back, rescue", [("test-results", "USB stick and updates")]),
    ("The installer never touches a disk that wasn't selected", [("test-results-phase3", "Installer")]),
    ("Mac apps, Android apps and extras", [
        ("test-results-phase6-mac", "Mac apps"),
        ("test-results-phase6-android", "Android apps"),
        ("test-results-phase6-extras-kde", "Extras on KDE"),
        ("test-results-phase6-extras-gnome", "Extras on GNOME")]),
]



class Row:
    def __init__(self, cells):
        self.cells = cells

    def group(self, i):
        return self.cells[i - 1]


def parse_row(line):
    """A table row: | check | result | detail |. The detail may itself hold "|"."""
    if not line.startswith("|"):
        return None
    cells = [c.strip() for c in line.strip().strip("|").split("|")]
    if len(cells) < 2 or cells[1].lower() not in ("pass", "fail", "warning", "skip", "info"):
        return None
    return Row([cells[0], cells[1], "|".join(cells[2:])])


def readme(branch):
    try:
        subprocess.run(["git", "fetch", "-q", "origin", branch], check=True, capture_output=True)
        return subprocess.run(["git", "show", "FETCH_HEAD:README.md"], check=True, capture_output=True,
                              text=True).stdout
    except subprocess.CalledProcessError:
        return ""


def main():
    out, total, passed, problems = [], 0, 0, []
    for title, branches in SECTIONS:
        out.append(f"\n## {title}\n\n| Test | Checks passed | Commit | Run |\n|---|---|---|---|")
        for branch, name in branches:
            text = readme(branch)
            commit = (re.search(r"Commit: (\S+(?: \(\S+\))?)", text) or [None, "?"])[1]
            run = (re.search(r"(https://github\.com/\S+/actions/runs/\d+)", text) or [None, ""])[1]
            rows = [parse_row(ln) for ln in text.splitlines()]
            rows = [m for m in rows if m and m.group(1) != "Check"]
            ok = [m for m in rows if m.group(2) == "pass"]
            bad = [m for m in rows if m.group(2).lower() == "fail"]
            total += len(ok) + len(bad)
            passed += len(ok)
            for m in bad:
                problems.append(f"- **{name}:** {m.group(1)} ({m.group(3)[:160]})")
            warn = [m for m in rows if m.group(2) == "warning"]
            for m in warn:
                problems.append(f"- **{name}** (warning, not counted): {m.group(1)} ({m.group(3)[:160]})")
            if not rows:
                cell = "no results"
            else:
                cell = f"{len(ok)} of {len(ok) + len(bad)}"
            link = f"[run]({run})" if run else ""
            out.append(f"| {name} | {cell} | {commit} | {link} |")
    print("# Full test\n")
    print("Every automatic test from the plan, run in virtual machines on GitHub. "
          "Only what a test shows is counted as working. Pictures and full details are on each "
          "`test-results-*` branch.\n")
    print(f"**{passed} of {total} checks passed.**")
    print("\n".join(out))
    print("\n## Checks that didn't pass, and warnings\n")
    print("\n".join(problems) if problems else "None.")
    print("\nSee [KNOWN-PROBLEMS.md](KNOWN-PROBLEMS.md) for what isn't covered by a test.")


if __name__ == "__main__":
    sys.exit(main())
