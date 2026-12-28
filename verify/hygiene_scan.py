#!/usr/bin/env python3
"""Hygiene self-check for the Paper 6 repository.

Checks every tracked file (all files except .git/) for:
  - local absolute paths and internal tool/agent names,
  - unrelated private project names and private contact details,
  - __pycache__ directories and .pyc files,
  - valid UTF-8 for text files, and parseable JSON / CSV data files.
Exit code 0 only if every check passes.
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent

# Patterns are assembled from pieces so this scanner does not match its own source.
FORBIDDEN = [
    "/" + "workspace/",
    "/" + "home/" + "box/",
    "/" + "cursor/",
    "Ultimate" + " Bot",
    "Physics" + " Builder",
    "Physics" + " Critical Reviewer",
    "SWE" + " Builder",
    "SWE" + " Critical Reviewer",
    "Sec" + "onda",
    "Chief" + " of Staff",
    "Grok" + " Bot",
    "Hexagon" + " Theory",
    "Cage" + " Trap",
    "Cage" + "Lab",
    "Hex" + "field",
    "seal" + "pistachio",
    "jamiemcghee922" + "@" + "gmail.com",
]
TEXT_SUFFIXES = {".md", ".txt", ".py", ".sh", ".json", ".csv", ".cff", ".html", ""}


def iter_files():
    for p in sorted(REPO.rglob("*")):
        rel = p.relative_to(REPO)
        if rel.parts and rel.parts[0] == ".git":
            continue
        yield p, rel


def main() -> int:
    problems = []
    n_files = 0
    n_json = 0
    n_csv = 0
    for p, rel in iter_files():
        if p.is_dir():
            if p.name == "__pycache__":
                problems.append(f"__pycache__ directory present: {rel}")
            continue
        if p.suffix == ".pyc":
            problems.append(f".pyc file present: {rel}")
            continue
        n_files += 1
        raw = p.read_bytes()
        if p.suffix.lower() not in TEXT_SUFFIXES:
            continue  # PNG and PDF are binary
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            problems.append(f"not valid UTF-8: {rel}")
            continue
        low = text.lower()
        for pat in FORBIDDEN:
            if pat.lower() in low:
                problems.append(f"forbidden string {pat!r} in {rel}")
        if p.suffix == ".json":
            try:
                json.loads(text)
                n_json += 1
            except json.JSONDecodeError as e:
                problems.append(f"invalid JSON {rel}: {e}")
        elif p.suffix == ".csv":
            try:
                rows = list(csv.reader(text.splitlines()))
                if not rows:
                    raise ValueError("empty CSV")
                width = len(rows[0])
                for i, row in enumerate(rows[1:], start=2):
                    if len(row) != width:
                        raise ValueError(f"row {i} has {len(row)} fields, header has {width}")
                n_csv += 1
            except Exception as e:  # noqa: BLE001
                problems.append(f"invalid CSV {rel}: {e}")
    if problems:
        for x in problems:
            print("  [FAIL]", x)
        print(f"HYGIENE SCAN FAILED ({len(problems)} problem(s)).")
        return 1
    print(f"HYGIENE SCAN PASSED: {n_files} files checked, 0 local-path leaks, 0 internal names, "
          f"no __pycache__/.pyc, all text UTF-8, {n_json} JSON and {n_csv} CSV files valid.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
