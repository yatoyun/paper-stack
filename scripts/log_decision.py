#!/usr/bin/env python3
"""Append-only decision trail logger for .paper-stack/decisions.tsv.

Inspired by pstack's show-me-your-work skill: keeps one canonical TSV row per
non-trivial research/writing decision (ts, phase, decision, why, evidence, result).

Commands:
  log     append one sanitized decision row (creates the TSV header on first use)
  check   verify an existing decisions.tsv has a valid header and 6-column rows

Python 3.10+ standard library only. No network.
"""

from __future__ import annotations

import argparse
import datetime as dt
import re
import sys
from pathlib import Path

HEADER = ("ts", "phase", "decision", "why", "evidence", "result")
FORMULA_PREFIXES = ("=", "+", "-", "@")


def sanitize_cell(value: str) -> str:
    """Keep cells single-line, strip tabs/control chars, and neutralize formula prefixes."""
    cleaned = re.sub(r"[\t\r\n]+", " ", value).strip()
    cleaned = re.sub(r"[\x00-\x1f\x7f]", "", cleaned)
    if cleaned and cleaned[0] in FORMULA_PREFIXES:
        cleaned = "'" + cleaned
    return cleaned


def append_row(
    log_path: Path,
    phase: str,
    decision: str,
    why: str,
    evidence: str,
    result: str,
    ts: str | None = None,
) -> str:
    stamp = ts or dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    cells = [
        sanitize_cell(stamp),
        sanitize_cell(phase),
        sanitize_cell(decision),
        sanitize_cell(why),
        sanitize_cell(evidence),
        sanitize_cell(result),
    ]
    if any(not c for c in cells):
        raise ValueError("every column (phase, decision, why, evidence, result) must be non-empty")
    log_path.parent.mkdir(parents=True, exist_ok=True)
    need_header = not log_path.exists() or log_path.stat().st_size == 0
    row = "\t".join(cells) + "\n"
    with log_path.open("a", encoding="utf-8") as f:
        if need_header:
            f.write("\t".join(HEADER) + "\n")
        f.write(row)
    return row


def check_log(log_path: Path) -> list[str]:
    if not log_path.is_file():
        return [f"not found: {log_path}"]
    problems: list[str] = []
    lines = log_path.read_text(encoding="utf-8", errors="replace").splitlines()
    if not lines:
        return ["file is empty"]
    header = tuple(lines[0].split("\t"))
    if header != HEADER:
        problems.append(f"line 1: expected header {HEADER!r}, got {header!r}")
    for i, line in enumerate(lines[1:], start=2):
        if not line.strip():
            problems.append(f"line {i}: blank line")
            continue
        cols = line.split("\t")
        if len(cols) != len(HEADER):
            problems.append(f"line {i}: expected {len(HEADER)} columns, got {len(cols)}")
            continue
        for name, val in zip(HEADER, cols):
            if not val.strip():
                problems.append(f"line {i}: empty `{name}` cell")
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)

    p_log = sub.add_parser("log", help="append one decision row to decisions.tsv")
    p_log.add_argument("--file", default=".paper-stack/decisions.tsv", help="path to decisions.tsv")
    p_log.add_argument("--phase", required=True, help="workflow phase (architect, arena, interrogate, lock, outline, write, verify, review, figure, reflect, start)")
    p_log.add_argument("--decision", required=True, help="what was chosen or done, one line")
    p_log.add_argument("--why", required=True, help="plain-language reason")
    p_log.add_argument("--evidence", required=True, help="pointer (E-ID, C-ID, file:line, report path, commit SHA)")
    p_log.add_argument("--result", required=True, help="outcome or state (approved, narrowed, dropped, verified, open, superseded)")
    p_log.add_argument("--ts", help="optional ISO8601 UTC timestamp (defaults to now)")

    p_chk = sub.add_parser("check", help="validate decisions.tsv format")
    p_chk.add_argument("--file", default=".paper-stack/decisions.tsv", help="path to decisions.tsv")

    args = parser.parse_args(argv)
    path = Path(args.file)
    if args.command == "log":
        try:
            row = append_row(path, args.phase, args.decision, args.why, args.evidence, args.result, args.ts)
        except ValueError as e:
            print(f"Error: {e}", file=sys.stderr)
            return 2
        print(row, end="")
        return 0
    if args.command == "check":
        problems = check_log(path)
        if problems:
            for p in problems:
                print(f"- {p}", file=sys.stderr)
            return 1
        print(f"OK: {path}")
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main())
