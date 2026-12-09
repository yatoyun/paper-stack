#!/usr/bin/env python3
"""Blind two outputs for a judge, then reveal which was which.

  blind_pair.py make A B --out DIR --key KEYFILE [--seed N] [--counterbalance] [--force]
  blind_pair.py reveal --key KEYFILE
  blind_pair.py verdict --key KEYFILE --pass1 X|Y|tie --pass2 X|Y|tie
  blind_pair.py audit-transcript LOG.jsonl [--expect STR ...] [--forbid STR ...]

`make` copies A and B to DIR/X<ext> and DIR/Y<ext> in random order and writes the
mapping to KEYFILE, which must be outside DIR, both as written and after following
links. With `--counterbalance`, `make` creates DIR/pass1/{X,Y}<ext> and the swapped
order DIR/pass2/{X,Y}<ext> so pairwise judging cancels position bias.
`verdict` resolves two counterbalanced judge passes to A, B or tie (order flips count
as ties) and reports word-count ratio to surface verbosity bias.
`audit-transcript` checks a local session JSONL transcript for expected file opens
(manipulation adherence) and forbidden strings (contamination), never relying on
agent self-report.

Python 3.10+ standard library only. No network.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import random
import re
import sys
import unicodedata
from pathlib import Path

STRONG_MARKERS = [
    (re.compile(r"\.paper-stack|paper-stack|paper_audit|log_decision|story-lock|claims\.md|outline\.md|decisions\.tsv", re.I), "paper-stack file or tool name"),
    (re.compile(r"\bP-[a-z]+-\d+\b"), "paragraph ID such as P-intro-2"),
    (re.compile(r"\bU\d{1,2}\b"), "unslop rule ID such as U3"),
]
WEAK_MARKERS = [
    (re.compile(r"\b[CEF]\d{1,3}\b"), "ledger or finding ID such as C4, E2 or F3"),
]


def scan(text: str) -> tuple[list[str], list[str]]:
    strong, weak = [], []
    for pattern, label in STRONG_MARKERS:
        hits = sorted(set(pattern.findall(text)))
        if hits:
            strong.append(f"{label}: {', '.join(hits[:5])}")
    for pattern, label in WEAK_MARKERS:
        hits = sorted(set(pattern.findall(text)))
        if hits:
            weak.append(f"{label}: {', '.join(hits[:5])}")
    return strong, weak


def same_file(p: Path, q: Path) -> bool:
    """Do two paths name one file on disk? This also holds across case on case-insensitive
    file systems and across links."""
    try:
        return p.exists() and q.exists() and p.samefile(q)
    except OSError:
        return False


def inside(path: Path, folder: Path) -> bool:
    """Is path in folder, as written or after following links? Case and Unicode form are
    ignored, as the macOS default file system ignores them. This may refuse two folders
    that a case-sensitive file system keeps apart, which is the safe side."""

    def fold(p: str) -> Path:
        return Path(unicodedata.normalize("NFC", p).casefold())

    written = fold(os.path.abspath(path)), fold(os.path.abspath(folder))
    real = fold(os.path.realpath(path)), fold(os.path.realpath(folder))
    return any(p.is_relative_to(f) for p, f in (written, real))


def create(path: Path, data: bytes) -> None:
    """Write a new file. Raises FileExistsError when anything has this name already, even
    a link that points nowhere, so nothing is ever written through a link."""
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)  # O_EXCL also refuses any link
    with os.fdopen(fd, "wb") as f:
        f.write(data)


def make(args: argparse.Namespace) -> int:
    a, b = Path(args.a), Path(args.b)
    for p in (a, b):
        if not p.is_file():
            print(f"Not a file: {p}", file=sys.stderr)
            return 2
    if a.suffix != b.suffix:
        print(f"The files have different extensions ({a.suffix} and {b.suffix}). The extension would reveal which is which.", file=sys.stderr)
        return 2
    out, key = Path(args.out), Path(args.key)
    if same_file(a, b):
        print("A and B are the same file.", file=sys.stderr)
        return 2
    if inside(key, out):
        print(
            "Put the key file outside the output folder, or the judge can read it. Paths are compared as "
            "written and after following links, and without case, because the macOS default file system ignores it.",
            file=sys.stderr,
        )
        return 2
    if os.path.lexists(key):
        print(f"{key} already exists. Use a new key path: nothing is overwritten, even with --force.", file=sys.stderr)
        return 1
    if os.path.lexists(out) and not out.is_dir():
        print(f"{out} is not a folder.", file=sys.stderr)
        return 2
    taken = sorted(p.name for p in out.iterdir()) if out.is_dir() else []
    if taken:
        print(
            f"{out} is not empty ({', '.join(taken[:5])}). The judge receives the whole folder, so use a new, "
            "empty folder. Nothing is overwritten, even with --force.",
            file=sys.stderr,
        )
        return 1
    refused = False
    for label, p in (("A", a), ("B", b)):
        strong, weak = scan(p.read_text(encoding="utf-8", errors="replace"))
        for w in weak:
            print(f"Warning ({label}, {p}): {w}", file=sys.stderr)
        for s in strong:
            print(f"Revealing mark ({label}, {p}): {s}", file=sys.stderr)
            refused = True
    if refused and not args.force:
        print("Refused: remove the marks above, or pass --force.", file=sys.stderr)
        return 1
    rng = random.Random(args.seed) if args.seed is not None else random.SystemRandom()
    order = [a, b]
    rng.shuffle(order)
    names = {str(a.resolve()): "A", str(b.resolve()): "B"}
    word_counts = {
        "A": len(re.findall(r"\S+", a.read_text(encoding="utf-8", errors="replace"))),
        "B": len(re.findall(r"\S+", b.read_text(encoding="utf-8", errors="replace"))),
    }
    if getattr(args, "counterbalance", False):
        pass1_dir, pass2_dir = out / "pass1", out / "pass2"
        pass1_targets = [pass1_dir / f"X{a.suffix}", pass1_dir / f"Y{a.suffix}"]
        pass2_targets = [pass2_dir / f"X{a.suffix}", pass2_dir / f"Y{a.suffix}"]
        mapping = {
            "counterbalanced": True,
            "pass1": {
                "X": {"input": names[str(order[0].resolve())], "path": str(order[0].resolve())},
                "Y": {"input": names[str(order[1].resolve())], "path": str(order[1].resolve())},
            },
            "pass2": {
                "X": {"input": names[str(order[1].resolve())], "path": str(order[1].resolve())},
                "Y": {"input": names[str(order[0].resolve())], "path": str(order[0].resolve())},
            },
            "word_counts": word_counts,
            "created": dt.datetime.now().isoformat(timespec="seconds"),
        }
        try:
            pass1_dir.mkdir(parents=True, exist_ok=True)
            pass2_dir.mkdir(parents=True, exist_ok=True)
            for source, target in zip(order, pass1_targets):
                create(target, source.read_bytes())
            for source, target in zip(reversed(order), pass2_targets):
                create(target, source.read_bytes())
            key.parent.mkdir(parents=True, exist_ok=True)
            create(key, (json.dumps(mapping, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
        except OSError as e:
            print(f"Could not write a new file ({e}). Nothing was overwritten. Start again with a new folder and key path.", file=sys.stderr)
            return 1
        print(
            f"Wrote counterbalanced passes in {pass1_dir} and {pass2_dir}. "
            f"The key is in {key}. Run two fresh judge passes (one per folder) and pass both to `verdict`."
        )
        return 0

    targets = [out / f"X{a.suffix}", out / f"Y{a.suffix}"]
    mapping = {
        "X": {"input": names[str(order[0].resolve())], "path": str(order[0].resolve())},
        "Y": {"input": names[str(order[1].resolve())], "path": str(order[1].resolve())},
        "word_counts": word_counts,
        "created": dt.datetime.now().isoformat(timespec="seconds"),
    }
    try:
        out.mkdir(parents=True, exist_ok=True)
        for source, target in zip(order, targets):
            create(target, source.read_bytes())
        key.parent.mkdir(parents=True, exist_ok=True)
        create(key, (json.dumps(mapping, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
    except OSError as e:
        print(f"Could not write a new file ({e}). Nothing was overwritten. Start again with a new folder and key path.", file=sys.stderr)
        return 1
    print(f"Wrote {targets[0]} and {targets[1]}. The key is in {key}. Give the judge only {out}, which holds nothing else.")
    return 0


def reveal(args: argparse.Namespace) -> int:
    key = Path(args.key)
    if not key.is_file():
        print(f"Key not found: {key}", file=sys.stderr)
        return 2
    mapping = json.loads(key.read_text(encoding="utf-8"))
    if mapping.get("counterbalanced"):
        for p in ("pass1", "pass2"):
            for label in ("X", "Y"):
                entry = mapping[p][label]
                print(f"{p} {label} = {entry['input']} ({entry['path']})")
    else:
        for label in ("X", "Y"):
            print(f"{label} = {mapping[label]['input']} ({mapping[label]['path']})")
    wc = mapping.get("word_counts")
    if wc:
        print(f"Word counts: A={wc['A']}, B={wc['B']}")
    return 0


def verdict(args: argparse.Namespace) -> int:
    key = Path(args.key)
    if not key.is_file():
        print(f"Key not found: {key}", file=sys.stderr)
        return 2
    mapping = json.loads(key.read_text(encoding="utf-8"))
    if not mapping.get("counterbalanced"):
        print("Key was not created with --counterbalance.", file=sys.stderr)
        return 2

    def resolve_pick(pass_name: str, pick: str) -> str:
        p = pick.strip().upper()
        if p == "TIE":
            return "tie"
        if p in ("X", "Y"):
            return mapping[pass_name][p]["input"]
        raise ValueError(f"invalid pick `{pick}` (expected X, Y or tie)")

    try:
        r1 = resolve_pick("pass1", args.pass1)
        r2 = resolve_pick("pass2", args.pass2)
    except ValueError as e:
        print(f"Error: {e}", file=sys.stderr)
        return 2

    if r1 == r2:
        final, note = r1, "consistent across both orders"
    elif r1 == "tie" or r2 == "tie":
        final, note = "tie", f"one pass tied ({r1} vs {r2}); counted as tie"
    else:
        final, note = "tie", f"order flip ({r1} in pass1, {r2} in pass2 — position bias); counted as tie"

    print(f"Pass 1 -> {r1}")
    print(f"Pass 2 -> {r2}")
    print(f"Verdict: {final} ({note})")
    wc = mapping.get("word_counts")
    if wc:
        longer = "A" if wc["A"] > wc["B"] else ("B" if wc["B"] > wc["A"] else "equal")
        ratio = (max(wc["A"], wc["B"]) / max(1, min(wc["A"], wc["B"])))
        flag = " (check verbosity bias)" if final in ("A", "B") and final == longer and ratio >= 1.25 else ""
        print(f"Word counts: A={wc['A']}, B={wc['B']} (ratio {ratio:.2f}x){flag}")
    return 0


def audit_transcript(args: argparse.Namespace) -> int:
    log_path = Path(args.transcript)
    if not log_path.is_file():
        print(f"Transcript not found: {log_path}", file=sys.stderr)
        return 2
    raw_lines = log_path.read_text(encoding="utf-8", errors="replace").splitlines()
    corpus = "\n".join(raw_lines)
    expects = args.expect or []
    forbids = args.forbid or []
    missing = [e for e in expects if e not in corpus]
    leaked = [f for f in forbids if f in corpus]
    print(f"Transcript: {log_path} ({len(raw_lines)} line(s))")
    for e in expects:
        status = "FOUND" if e not in missing else "MISSING"
        print(f"- expect `{e}`: {status}")
    for f in forbids:
        status = "LEAKED" if f in leaked else "clean"
        print(f"- forbid `{f}`: {status}")
    ok = not missing and not leaked
    print(f"AUDIT: {'PASS' if ok else 'FAIL'}")
    return 0 if ok else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    p_make = sub.add_parser("make", help="copy A and B to X and Y in random order")
    p_make.add_argument("a")
    p_make.add_argument("b")
    p_make.add_argument("--out", required=True, help="a new or empty folder for X and Y; give only this folder to the judge")
    p_make.add_argument("--key", required=True, help="where to save the mapping; must be outside --out")
    p_make.add_argument("--seed", type=int, help="fixed seed, for tests only")
    p_make.add_argument("--counterbalance", action="store_true", help="create pass1 and swapped pass2 folders to cancel position bias")
    p_make.add_argument("--force", action="store_true", help="run although a file holds revealing marks (it never overwrites anything)")
    p_reveal = sub.add_parser("reveal", help="print which input became X and Y")
    p_reveal.add_argument("--key", required=True)
    p_verdict = sub.add_parser("verdict", help="resolve two counterbalanced judge passes to A, B or tie")
    p_verdict.add_argument("--key", required=True)
    p_verdict.add_argument("--pass1", required=True, help="judge preference on pass1: X, Y or tie")
    p_verdict.add_argument("--pass2", required=True, help="judge preference on pass2: X, Y or tie")
    p_audit = sub.add_parser("audit-transcript", help="check a session JSONL transcript for adherence and contamination")
    p_audit.add_argument("transcript", help="path to the local session JSONL transcript")
    p_audit.add_argument("--expect", action="append", default=[], help="substring expected to appear in the transcript (repeatable)")
    p_audit.add_argument("--forbid", action="append", default=[], help="substring forbidden from appearing in the transcript (repeatable)")
    args = parser.parse_args(argv)
    if args.command == "make":
        return make(args)
    if args.command == "reveal":
        return reveal(args)
    if args.command == "verdict":
        return verdict(args)
    return audit_transcript(args)


if __name__ == "__main__":
    sys.exit(main())
