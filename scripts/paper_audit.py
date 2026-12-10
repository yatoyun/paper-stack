#!/usr/bin/env python3
"""Mechanical checks behind paper-stack's write, unslop and verify workflows.

The script lists candidates and mismatches. An agent or a person judges each item in
context. Passing every check does not mean that the paper is correct.

Read-only: it reads only the paths it is given, prints to stdout, and makes no network
calls. Python 3.10+ standard library only.

Commands:
  numbers       numbers in the manuscript, optionally matched against result files, with
                their sign; for CSV and TSV files, group means, spreads and differences
                count too
  cites         citation keys against .bib files
  terms         variants that the story lock's Terms table says to avoid
  placeholders  [CITE: ...], [EVIDENCE: ...], [NUMBER: ...], \\todo and similar markers
  flags         sentence candidates for the unslop rules (U2, U3, U4, U7, U8, U9, U10, U11, U14)
  all           every check above in one report
  gate          is the story lock approved, and unchanged together with claims.md,
                evidence.md and the files evidence.md cites? Is the outline confirmed for
                it, and within its scope?
  hash          the hash to record when a lock is proposed (its body, claims.md,
                evidence.md and the files evidence.md cites; refused when the lock's
                scope goes beyond the latest interrogate run) or an outline is presented
  aggregates    n, mean and standard deviation per group of a per-run CSV or TSV results
                table, and per-seed differences between groups that ran the same seeds
  lint-state    structural checks across .paper-stack/ (claims statuses, lock threads,
                outline coverage, and findings with missing evidence)
  status        concise current-state capsule for .paper-stack/ and next recommended mode
  macros        LaTeX \\newcommand definitions from per-run CSV/TSV aggregates (stdout only)
"""

from __future__ import annotations

import argparse
import bisect
import csv
import hashlib
import io
import json
import math
import re
import statistics
import sys
from collections import Counter
from dataclasses import asdict, dataclass, field
from decimal import ROUND_HALF_EVEN, ROUND_HALF_UP, Decimal, InvalidOperation
from pathlib import Path

MAX_BYTES = 20 * 1024 * 1024
MAX_SOURCE_NUMBERS = 200_000
MANUSCRIPT_SUFFIXES = {".tex", ".md", ".markdown"}
SKIP_DIRS = {".git", ".paper-stack", "node_modules", "__pycache__"}

NOTE = (
    "Candidates and mismatches only. Judge each item in context. "
    "Passing these checks does not mean the paper is correct."
)

# --------------------------------------------------------------------------- loading


@dataclass
class Doc:
    path: Path
    name: str
    raw: str  # comments and text outside the document body replaced by spaces
    masked: str  # raw, with non-prose commands and URLs also replaced by spaces
    prose: str  # masked, with command names, braces, math and tables replaced by spaces
    line_starts: list[int]

    def line_of(self, offset: int) -> int:
        return bisect.bisect_right(self.line_starts, offset)

    def line_text(self, line: int) -> str:
        start = self.line_starts[line - 1]
        end = self.raw.find("\n", start)
        return self.raw[start : end if end != -1 else len(self.raw)]


def blank(text: str, start: int, end: int) -> str:
    """Replace characters in [start, end) with spaces, keeping newlines and length."""
    if start >= end:
        return text
    middle = re.sub(r"[^\n]", " ", text[start:end])
    return text[:start] + middle + text[end:]


def blank_spans(text: str, spans: list[tuple[int, int]]) -> str:
    chars = list(text)
    for start, end in spans:
        for i in range(start, min(end, len(chars))):
            if chars[i] != "\n":
                chars[i] = " "
    return "".join(chars)


def strip_tex_comments(text: str) -> str:
    lines = []
    for line in text.split("\n"):
        cut = None
        i = 0
        while True:
            j = line.find("%", i)
            if j == -1:
                break
            k, slashes = j - 1, 0
            while k >= 0 and line[k] == "\\":
                slashes += 1
                k -= 1
            if slashes % 2 == 0:
                cut = j
                break
            i = j + 1
        lines.append(line if cut is None else line[:cut] + " " * (len(line) - cut))
    return "\n".join(lines)


def blank_outside_document(text: str) -> str:
    begin = re.search(r"\\begin\{document\}", text)
    if begin:
        text = blank(text, 0, begin.end())
    end = re.search(r"\\end\{document\}", text)
    if end:
        text = blank(text, end.start(), len(text))
    return text


# Commands whose name and every following [..] or {..} argument are not prose.
MASK_ALL = {
    "label", "ref", "eqref", "cref", "Cref", "autoref", "pageref", "nameref", "vref",
    "cite", "citep", "citet", "citealp", "citealt", "citeauthor", "citeyear",
    "citeyearpar", "parencite", "textcite", "autocite", "footcite", "smartcite",
    "supercite", "nocite", "Citet", "Citep", "Textcite", "Parencite", "Autocite",
    "url", "href", "input", "include", "includegraphics", "includepdf", "usepackage",
    "RequirePackage", "documentclass", "bibliography", "bibliographystyle",
    "addbibresource", "printbibliography", "vspace", "hspace", "vskip", "hskip",
    "setlength", "addtolength", "setcounter", "addtocounter", "newcommand",
    "renewcommand", "providecommand", "DeclareMathOperator", "definecolor",
    "hypersetup", "linespread", "captionsetup", "rule", "cline", "cmidrule",
    "newcolumntype", "arraystretch", "fontsize", "setstretch", "cellcolor",
    "rowcolor", "columncolor",
}
# Commands whose first N brace arguments are not prose; later arguments are content.
MASK_FIRST = {
    "multicolumn": 2, "multirow": 2, "resizebox": 2, "scalebox": 1, "textcolor": 1,
    "colorbox": 1, "rotatebox": 1, "raisebox": 1, "makebox": 0, "parbox": 1,
    "adjustbox": 1,
}
# Environments whose opening arguments are layout (widths, column specs).
ENV_ARGS = {
    "tabular": 1, "tabular*": 2, "tabularx": 2, "tabulary": 2, "array": 1,
    "longtable": 1, "tblr": 1, "minipage": 1, "wrapfigure": 2, "wraptable": 2,
    "subfigure": 1, "subtable": 1, "multicols": 1,
}
# Environments that are not running prose (tables, math, code).
NON_PROSE_ENVS = (
    "tabular", "tabular*", "tabularx", "tabulary", "array", "longtable", "tblr",
    "equation", "equation*", "align", "align*", "gather", "gather*", "multline",
    "multline*", "eqnarray", "eqnarray*", "verbatim", "lstlisting", "minted",
    "algorithmic", "algorithm", "algorithm2e", "thebibliography",
)
CMD_RE = re.compile(r"\\([A-Za-z]+)(\*?)")
DIMENSION_RE = re.compile(
    r"[-+]?\d*\.?\d+\s*\\(?:linewidth|textwidth|columnwidth|hsize|textheight|paperwidth)"
    r"|[-+]?\d*\.?\d+(?:pt|mm|cm|in|em|ex|bp|sp|pc|dd)\b"
)
URL_RE = re.compile(r"https?://[^\s}{)\]]+")


def group_end(text: str, i: int) -> int:
    """Return the index after the balanced group that opens at text[i], or -1."""
    open_ch = text[i]
    close_ch = {"{": "}", "[": "]", "(": ")"}[open_ch]
    depth = 0
    j = i
    while j < len(text):
        c = text[j]
        if c == "\\":
            j += 2
            continue
        if c == open_ch:
            depth += 1
        elif c == close_ch:
            depth -= 1
            if depth == 0:
                return j + 1
        j += 1
    return -1


def skip_space(text: str, i: int) -> int:
    while i < len(text) and text[i] in " \t":
        i += 1
    return i


def braced_arg(text: str, i: int) -> tuple[int, str] | None:
    """For a command name that ends at text[i], skip optional `[...]` arguments and read the
    `{...}` argument as a balanced group: (index after it, its inner text), or None."""
    i = skip_space(text, i)
    while i < len(text) and text[i] == "[":
        end = group_end(text, i)
        if end == -1:
            return None
        i = skip_space(text, end)
    if i >= len(text) or text[i] != "{":
        return None
    end = group_end(text, i)
    if end == -1:
        return None
    return end, text[i + 1 : end - 1]


def consume_args(text: str, i: int, braces: int | None, openers: str = "[{") -> int:
    """Consume optional [..] args and `braces` {..} args (None: all args)."""
    taken = 0
    while True:
        j = skip_space(text, i)
        if j >= len(text) or text[j] not in openers:
            return i
        if text[j] == "{" and braces is not None and taken >= braces:
            return i
        end = group_end(text, j)
        if end == -1:
            return i
        if text[j] == "{":
            taken += 1
        i = end


def mask_tex_commands(text: str) -> str:
    spans: list[tuple[int, int]] = []
    for m in CMD_RE.finditer(text):
        name = m.group(1)
        start, i = m.start(), m.end()
        if name in MASK_ALL:
            openers = "([{" if name == "cmidrule" else "[{"
            spans.append((start, consume_args(text, i, None, openers)))
        elif name in MASK_FIRST:
            spans.append((start, consume_args(text, i, MASK_FIRST[name])))
        elif name in ("begin", "end"):
            j = skip_space(text, i)
            if j < len(text) and text[j] == "{":
                end = group_end(text, j)
                if end == -1:
                    continue
                env = text[j + 1 : end - 1].strip()
                if name == "begin":
                    end = consume_args(text, end, ENV_ARGS.get(env, 0))
                spans.append((start, end))
    text = blank_spans(text, spans)
    text = blank_spans(text, [m.span() for m in DIMENSION_RE.finditer(text)])
    return blank_spans(text, [m.span() for m in URL_RE.finditer(text)])


def tex_prose(masked: str) -> str:
    spans = []
    for env in NON_PROSE_ENVS:
        pattern = re.compile(
            r"\\begin\{" + re.escape(env) + r"\}.*?\\end\{" + re.escape(env) + r"\}", re.S
        )
        spans.extend(m.span() for m in pattern.finditer(masked))
    text = blank_spans(masked, spans)
    chars = list(text)
    for m in re.finditer(r"\$\$.*?\$\$|\\\[.*?\\\]|\$[^$]*\$|\\\(.*?\\\)", text, re.S):
        start, end = m.span()
        token = "[math]" if end - start >= 6 else "M"
        for k in range(start, end):
            if chars[k] != "\n":
                chars[k] = " "
        for k, ch in enumerate(token):
            chars[start + k] = ch
    text = "".join(chars)
    text = blank_spans(text, [m.span() for m in CMD_RE.finditer(text)])
    return re.sub(r"[{}~]", " ", text)


def md_raw(text: str) -> str:
    spans = [m.span() for m in re.finditer(r"<!--.*?-->", text, re.S)]
    spans += [m.span() for m in re.finditer(r"^```.*?^```", text, re.S | re.M)]
    return blank_spans(text, spans)


def md_masked(raw: str) -> str:
    spans = [m.span() for m in re.finditer(r"\[[^\]\n]*@[^\]\n]*\]", raw)]
    spans += [m.span() for m in URL_RE.finditer(raw)]
    spans += [m.span() for m in re.finditer(r"^\s*(?:#+\s*)?\d+(?:\.\d+)*[.)]\s", raw, re.M)]
    return blank_spans(raw, spans)


def md_prose(masked: str) -> str:
    spans = [m.span() for m in re.finditer(r"`[^`\n]*`", masked)]
    spans += [m.span() for m in re.finditer(r"^\s*\|.*\|\s*$", masked, re.M)]
    text = blank_spans(masked, spans)
    return re.sub(r"[*_#>]", " ", text)


def load_doc(path: Path, name: str) -> Doc:
    text = path.read_text(encoding="utf-8", errors="replace").replace("\r\n", "\n")
    if path.suffix == ".tex":
        raw = blank_outside_document(strip_tex_comments(text))
        masked = mask_tex_commands(raw)
        prose = tex_prose(masked)
    else:
        raw = md_raw(text)
        masked = md_masked(raw)
        prose = md_prose(masked)
    starts = [0] + [m.end() for m in re.finditer("\n", raw)]
    return Doc(path, name, raw, masked, prose, starts)


def expand(paths: list[str], suffixes: set[str] | None) -> tuple[list[tuple[Path, str]], list[str]]:
    found: list[tuple[Path, str]] = []
    warnings: list[str] = []
    for given in paths:
        p = Path(given)
        if p.is_dir():
            for child in sorted(p.rglob("*")):
                rel = child.relative_to(p)
                if any(part in SKIP_DIRS or part.startswith(".") for part in rel.parts):
                    continue
                if child.is_file() and (suffixes is None or child.suffix in suffixes):
                    found.append((child, str(Path(given) / rel)))
        elif p.is_file():
            found.append((p, given))
        else:
            warnings.append(f"not found: {given}")
    kept = []
    for p, name in found:
        if p.stat().st_size > MAX_BYTES:
            warnings.append(f"skipped (larger than {MAX_BYTES // 1024 // 1024} MB): {name}")
        else:
            kept.append((p, name))
    return kept, warnings


def load_docs(paths: list[str]) -> tuple[list[Doc], list[str]]:
    files, warnings = expand(paths, MANUSCRIPT_SUFFIXES)
    docs = []
    for p, name in files:
        if p.suffix not in MANUSCRIPT_SUFFIXES:
            warnings.append(f"skipped (not .tex or .md): {name}")
            continue
        docs.append(load_doc(p, name))
    return docs, warnings


def excerpt(text: str, start: int, end: int, width: int = 50) -> str:
    left = max(0, start - width)
    right = min(len(text), end + width)
    snippet = " ".join(text[left:right].split())
    return ("…" if left > 0 else "") + snippet + ("…" if right < len(text) else "")


@dataclass
class Item:
    check: str
    level: str  # error | warning | info
    location: str
    message: str
    context: str = ""


# --------------------------------------------------------------------------- numbers

SCI_RE = re.compile(
    r"(?<![\w.])(?P<sign>[-−+]?)(?:"
    r"\d+(?:\.\d+)?\s*(?:\\times|×|\\cdot)\s*10\s*\^\s*\{?\s*[-−]?\d+\s*\}?"
    r"|10\s*\^\s*\{\s*[-−]?\d+\s*\}"
    r"|\d+(?:\.\d+)?[eE][-+−]?\d+(?!\w))"
)
NUM_RE = re.compile(
    r"(?<![\w.\\^])(?<![A-Za-z][-/])(?<![_^]\{)"
    r"(?P<sign>[-−+]?)"
    r"(?P<num>\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+\.\d+|\.\d+|\d+)"
    r"(?P<suffix>[x×KMBGT])?"
    r"(?![\w])(?!\.\d)"
)
PERCENT_RE = re.compile(r"\s*\\?%")
LABEL_CONTEXT_RE = re.compile(
    r"(?:Table|Tab\.|Tables|Figure|Fig\.|Figs\.|Figures|Section|Sec\.|Sections|Eq\.|Eqs\.|"
    r"Equation|Chapter|Ch\.|Appendix|Algorithm|Alg\.|Line|Lines|Step|Stage|Phase|Rule|"
    r"Theorem|Lemma|Definition|Proposition|Corollary)[\s~]*\(?$"
)


@dataclass
class Number:
    doc: Doc
    offset: int
    end: int
    token: str
    value: Decimal | None
    kind: str
    places: int  # digits after the decimal point, used to round sources the same way
    suffix: str = ""  # x, ×, K, M, B, G or T written right after the digits
    signed: bool = False  # written with an explicit + or - sign


def to_decimal(token: str) -> Decimal | None:
    t = token.replace(",", "").replace("−", "-").strip()
    sci = re.match(r"^([-+]?\d+(?:\.\d+)?)\s*(?:\\times|×|\\cdot)\s*10\s*\^\s*\{?\s*([-+]?\d+)\s*\}?$", t)
    if sci:
        return Decimal(sci.group(1)).scaleb(int(sci.group(2)))
    pow10 = re.match(r"^([-+]?)10\s*\^\s*\{\s*([-+]?\d+)\s*\}$", t)
    if pow10:
        return Decimal(pow10.group(1) + "1").scaleb(int(pow10.group(2)))
    try:
        value = Decimal(t)
    except InvalidOperation:
        return None
    return value if value.is_finite() else None


def extract_numbers(doc: Doc) -> list[Number]:
    found: list[Number] = []
    work = doc.masked
    for m in SCI_RE.finditer(work):
        value = to_decimal(m.group(0))
        places = max(0, -value.normalize().as_tuple().exponent) if value is not None else 0
        found.append(Number(doc, m.start(), m.end(), m.group(0), value, "decimal", places, "", bool(m.group("sign"))))
    work = blank_spans(work, [(n.offset, n.end) for n in found])
    # Subscripts and superscripts are indices and powers, not reported values.
    work = blank_spans(work, [m.span() for m in re.finditer(r"[_^]\{[^{}]*\}|[_^]\d+", work)])
    for m in NUM_RE.finditer(work):
        start = m.start("num") if not m.group("sign") else m.start("sign")
        before = doc.raw[max(0, start - 16) : start]
        if LABEL_CONTEXT_RE.search(before):
            continue
        number = m.group("sign") + m.group("num")
        value = to_decimal(number)
        places = len(m.group("num").split(".", 1)[1]) if "." in m.group("num") else 0
        after = work[m.end() : m.end() + 3]
        if PERCENT_RE.match(after):
            kind = "percent"
        elif "." in m.group("num"):
            kind = "decimal"
        elif value is not None and 1900 <= value <= 2099 and "," not in number and not m.group("suffix"):
            kind = "year"
        else:
            kind = "integer"
        token = number + (m.group("suffix") or "")
        found.append(Number(doc, start, m.end(), token, value, kind, places, m.group("suffix") or "", bool(m.group("sign"))))
    found.sort(key=lambda n: n.offset)
    return found


# Columns that identify runs: seeds, folds, run or trial numbers, row IDs. pandas writes its
# index as an unnamed first column.
RUN_COLUMN_RE = re.compile(
    r"^(?:(?:random[_ -]?)?seeds?|folds?|runs?|trials?|repeats?|reps?|replicates?)(?:[_ -]?(?:id|idx|index|no|num|number))?$"
    r"|^(?:id|idx|index|(?:exp|experiment|job|row)[_ -]?id|unnamed: ?\d+)?$",
    re.I,
)
MISSING_CELLS = {"", "nan", "na", "n/a", "none", "null", "-", "inf", "+inf", "-inf"}
SCALE_SUFFIXES = {"K": 3, "M": 6, "B": 9, "G": 9, "T": 12}
PERCENT_HEADER_RE = re.compile(r"%|(?<![a-z])(?:pct|percent(?:age)?)(?![a-z])", re.I)
PERCENT_AFTER_RE = re.compile(r"\s*\\?%")
# Two-sided 95% critical values of Student's t by degrees of freedom. Between rows, the
# smaller df is used, which widens the interval slightly.
T975 = {
    1: "12.706", 2: "4.303", 3: "3.182", 4: "2.776", 5: "2.571", 6: "2.447", 7: "2.365", 8: "2.306",
    9: "2.262", 10: "2.228", 11: "2.201", 12: "2.179", 13: "2.160", 14: "2.145", 15: "2.131",
    16: "2.120", 17: "2.110", 18: "2.101", 19: "2.093", 20: "2.086", 21: "2.080", 22: "2.074",
    23: "2.069", 24: "2.064", 25: "2.060", 26: "2.056", 27: "2.052", 28: "2.048", 29: "2.045",
    30: "2.042", 40: "2.021", 60: "2.000", 120: "1.980",
}


def is_run_column(name: str) -> bool:
    return bool(RUN_COLUMN_RE.match(name.strip()))


def parse_cell(text: str) -> tuple[Decimal | None, bool]:
    """A table cell as a number, and whether it carries a % sign."""
    text = text.strip()
    m = re.match(r"^(.*?)\s*\\?%$", text)
    if m:
        return to_decimal(m.group(1)), True
    return to_decimal(text), False


def t975(df: int) -> Decimal:
    return Decimal(T975[max(k for k in T975 if k <= df)])


def sign_test_p(higher: int, lower: int) -> Decimal | None:
    """Exact two-sided sign test; ties are left out."""
    n = higher + lower
    if n == 0:
        return None
    tail = sum(math.comb(n, i) for i in range(min(higher, lower) + 1))
    return min(Decimal(2 * tail) / Decimal(2**n), Decimal(1))


@dataclass
class GroupStat:
    keys: list[str]  # the setting columns: text columns, and numeric columns named with --by
    group: tuple[str, ...]  # this group's values in those columns
    column: str
    n: int
    mean: Decimal
    sd: Decimal | None  # sample standard deviation (n - 1); None when n == 1
    population_sd: Decimal
    runs: dict[tuple[str, ...], Decimal]  # value per seed; empty when no column pairs runs
    percent: bool = False  # the column holds percents (a % sign in its name or cells)


@dataclass
class PairedDiff:
    column: str
    a: tuple[str, ...]  # the group with the higher mean
    b: tuple[str, ...]
    n: int  # seeds that both groups ran
    mean: Decimal  # mean of a - b over those seeds
    sd: Decimal | None  # sample standard deviation of a - b
    se: Decimal | None  # standard error of the mean difference, sd / sqrt(n)
    ci: tuple[Decimal, Decimal] | None  # 95% confidence interval of the mean difference (t, n - 1 df)
    a_higher: int  # seeds where a > b
    b_higher: int  # seeds where b > a
    sign_p: Decimal | None  # exact two-sided sign test
    percent: bool = False
    same_direction: bool = True  # False when most seeds favour b although a has the higher mean


@dataclass
class Table:
    keys: list[str]
    stats: list[GroupStat]
    paired: list[PairedDiff]
    problems: list[str]  # groups or columns left out, and why
    notes: list[str]
    by_found: set[str]  # the --by, --compare and --measure names that matched a column, lowercased
    pair_columns: list[str]  # run columns that can pair runs across groups (such as seed)
    compare: list[str] = field(default_factory=list)  # settings whose values are compared run by run
    group_count: int = 0


def role_conflicts(by: list[str] | None, compare: list[str] | None, measure: list[str] | None) -> list[str]:
    """Columns named both as a setting (by or compare) and as a measurement."""
    settings = {n.strip().lower() for n in (by or []) + (compare or [])}
    return sorted({n.strip() for n in measure or [] if n.strip().lower() in settings}, key=str.lower)


def spread(values: list[Decimal]) -> tuple[Decimal, Decimal | None, Decimal]:
    """Mean, sample standard deviation (None for one value) and population standard deviation."""
    n = len(values)
    mean = sum(values) / n
    squares = sum((v - mean) ** 2 for v in values)
    return mean, (squares / (n - 1)).sqrt() if n > 1 else None, (squares / n).sqrt()


def read_table(
    text: str,
    delimiter: str,
    by: list[str] | None = None,
    compare: list[str] | None = None,
    measure: list[str] | None = None,
) -> Table:
    """Group a per-run results table by its settings.

    Text columns are settings, and so are numeric columns named in `by` or `compare`, such
    as a noise rate or the method. Numeric columns named in `measure` are measurements;
    without `measure`, every other numeric column is. Run columns (seed, fold, run, an ID)
    are neither. A column named in `by`, `compare` or `measure` takes that role even when
    its name looks like a run column, and naming one column both as a setting and as a
    measurement raises ValueError. A run column whose values repeat across the table, such
    as a seed, can pair runs; one whose values never repeat names each row. A row with an
    empty pairing column cannot be paired, so its group is not paired either.

    Nothing is computed for a group that mixes settings: when a run repeats inside it, or
    when a numeric column that is not named as a measurement splits it into levels that
    each ran the same seeds. A measurement column that mixes values with and without a %
    sign is left out. Paired differences are computed only between groups that differ in
    a `compare` column alone and ran the same seeds, because only the researcher can say
    which runs share their data and initialization. Cells such as "nan" count as missing.
    A table without a header row has no groups.
    """
    conflicts = role_conflicts(by, compare, measure)
    if conflicts:
        raise ValueError(f"named both as a setting and as a measurement: {', '.join(conflicts)}")
    table = Table([], [], [], [], [], set(), [])
    try:
        rows = list(csv.DictReader(io.StringIO(text), delimiter=delimiter))
    except csv.Error:
        return table
    if not rows or not rows[0]:
        return table
    columns = [c for c in rows[0].keys() if c is not None]
    if all(to_decimal(c) is not None for c in columns):
        return table  # the first row is data, not a header

    def cell(row: dict[str, str], col: str) -> str:
        return (row.get(col) or "").strip()

    def missing(value: str) -> bool:
        return value.lower() in MISSING_CELLS

    def present(col: str, among: list[dict[str, str]] | None = None) -> list[str]:
        return [cell(r, col) for r in (rows if among is None else among) if not missing(cell(r, col))]

    def numeric(col: str) -> bool:
        cells = present(col)
        return bool(cells) and all(parse_cell(c)[0] is not None for c in cells)

    def lowered(names: list[str] | None) -> set[str]:
        return {n.strip().lower() for n in names or [] if n.strip()}

    def named(col: str) -> str:
        return col.strip().lower()

    comparing, measured = lowered(compare), lowered(measure)
    settings = lowered(by) | comparing
    run_cols = [c for c in columns if is_run_column(c) and named(c) not in settings | measured]
    pairing = [c for c in run_cols if len(set(present(c))) < len(present(c))]
    keys = [c for c in columns if c not in run_cols and named(c) not in measured and (named(c) in settings or not numeric(c))]
    numeric_cols = [c for c in columns if c not in run_cols and c not in keys and numeric(c)]
    measures = [c for c in numeric_cols if not measured or named(c) in measured]
    undeclared = [c for c in numeric_cols if named(c) not in measured]  # could be a setting in disguise
    for col in list(measures):
        if len({parse_cell(v)[1] for v in present(col)}) == 2:
            measures.remove(col)
            table.problems.append(
                f"column {col} mixes values with and without a % sign, so it was left out: write all its values in one unit"
            )
    percent_cols = {c for c in measures if PERCENT_HEADER_RE.search(c) or any(parse_cell(v)[1] for v in present(c))}
    table.keys = keys
    table.pair_columns = pairing
    table.compare = [c for c in keys if named(c) in comparing]
    table.by_found = {named(c) for c in columns} & (settings | measured)

    def run_id(row: dict[str, str]) -> tuple[str, ...] | None:
        """The values that pair this run with runs of other groups; None when any is empty."""
        ids = tuple(cell(row, c) for c in pairing)
        return None if not pairing or any(missing(v) for v in ids) else ids

    def separates(members: list[dict[str, str]], col: str) -> bool:
        """Would grouping by this column give every seed once per group?"""
        values = [cell(r, col) for r in members]
        if not 1 < len(set(values)) < len(values):
            return False
        for value in set(values):
            ids = [run_id(r) for r in members if cell(r, col) == value]
            ids = [i for i in ids if i is not None]
            if len(ids) != len(set(ids)):
                return False
        return True

    def hidden_setting(members: list[dict[str, str]]) -> tuple[str, str] | None:
        """A numeric column, not named as a measurement, whose values split the group into
        levels that each ran the same seeds: such a column is a setting."""
        for col in undeclared:
            levels: dict[str, list[dict[str, str]]] = {}
            for r in members:
                if not missing(cell(r, col)):
                    levels.setdefault(cell(r, col), []).append(r)
            if len(levels) < 2 or any(len(rs) < 2 for rs in levels.values()):
                continue
            for p in pairing:
                seeds = [present(p, rs) for rs in levels.values()]
                complete = all(len(s) == len(rs) == len(set(s)) for s, rs in zip(seeds, levels.values()))
                if complete and len({frozenset(s) for s in seeds}) == 1:
                    return col, p
        return None

    groups: dict[tuple[str, ...], list[dict[str, str]]] = {}
    for r in rows:
        groups.setdefault(tuple(cell(r, c) for c in keys), []).append(r)
    table.group_count = len(groups)
    for key, members in groups.items():
        label = ", ".join(key) or "all rows"
        counts = Counter(i for i in (run_id(r) for r in members) if i is not None)
        repeated = sorted(i for i, k in counts.items() if k > 1)
        if repeated:
            splitters = [c for c in undeclared if separates(members, c)]
            hint = f" Columns that would separate the settings: {', '.join(splitters)}." if splitters else ""
            table.problems.append(
                f"[{label}] has {', '.join(pairing)} {', '.join(repeated[0])} more than once, so it mixes "
                f"settings, and no statistics were computed for it.{hint} Name the setting columns with --by."
            )
            continue
        hidden = hidden_setting(members)
        if hidden:
            table.problems.append(
                f"[{label}] ran the same {hidden[1]} values under each value of {hidden[0]}, so {hidden[0]} looks "
                "like a setting, and no statistics were computed for it. Name it with --by, or with --measure if "
                "it is a measurement."
            )
            continue
        measured_rows = [r for r in members if any(parse_cell(cell(r, c))[0] is not None for c in measures)]
        unpaired = sum(1 for r in measured_rows if run_id(r) is None) if pairing else 0
        if unpaired:
            table.notes.append(
                f"[{label}] has {unpaired} run(s) with an empty {' or '.join(pairing)}, so its runs are not paired "
                "with other groups"
            )
        for col in measures:
            values: list[Decimal] = []
            runs: dict[tuple[str, ...], Decimal] = {}
            for r in members:
                v = parse_cell(cell(r, col))[0]
                if v is None:
                    continue
                values.append(v)
                rid = run_id(r)
                if rid is not None:
                    runs[rid] = v
            if values:
                mean, sd, population_sd = spread(values)
                stat = GroupStat(keys, key, col, len(values), mean, sd, population_sd, runs, col in percent_cols)
                table.stats.append(stat)
    if not pairing and any(s.n > 1 for s in table.stats) and (not run_cols or len(groups) > 1):
        which = f"the run columns ({', '.join(run_cols)}) never repeat, so they name rows" if run_cols else "no seed or run column"
        table.notes.append(
            f"{which}: the script cannot pair runs or check that each group is a single setting. "
            "If a numeric column is a setting (noise rate, λ, epochs), name it with --by"
        )
    table.paired = paired_differences(table.stats, [keys.index(c) for c in table.compare])
    return table


def paired_differences(stats: list[GroupStat], compared: list[int]) -> list[PairedDiff]:
    """Per-seed differences between groups that differ only in a compared setting (the key
    positions in `compared`) and ran the same seeds."""
    out: list[PairedDiff] = []
    usable = [s for s in stats if s.n > 1 and len(s.runs) == s.n]
    for i, s1 in enumerate(usable):
        for s2 in usable[i + 1 :]:
            if s1.column != s2.column or set(s1.runs) != set(s2.runs):
                continue
            differing = [k for k, (x, y) in enumerate(zip(s1.group, s2.group)) if x != y]
            if len(differing) != 1 or differing[0] not in compared:
                continue
            a, b = (s1, s2) if s1.mean >= s2.mean else (s2, s1)
            diffs = [a.runs[k] - b.runs[k] for k in sorted(a.runs)]
            mean, sd, _ = spread(diffs)
            n = len(diffs)
            se = sd / Decimal(n).sqrt() if sd is not None else None
            ci = (mean - t975(n - 1) * se, mean + t975(n - 1) * se) if se is not None else None
            higher = sum(d > 0 for d in diffs)
            lower = sum(d < 0 for d in diffs)
            out.append(
                PairedDiff(a.column, a.group, b.group, n, mean, sd, se, ci, higher, lower, sign_test_p(higher, lower), a.percent, higher >= lower)
            )
    return out


def table_aggregates(table: Table, name: str) -> list[tuple[Decimal, str, bool]]:
    """Means, spreads and mean differences of a per-run results table, as source values.

    Differences are computed in both directions between groups that differ in exactly one
    setting, so that a signed number in the text can match. Paired groups also give the
    standard deviation and standard error of their per-seed differences, and the ends of
    the 95% confidence interval of their mean in both directions. The flag says whether
    the value is a percent already.
    """
    out: list[tuple[Decimal, str, bool]] = []
    means: dict[tuple[tuple[str, ...], str], tuple[Decimal, bool]] = {}
    for s in table.stats:
        if s.n < 2 or s.sd is None:
            continue
        label = ", ".join(s.group) or "all rows"
        means[(s.group, s.column)] = (s.mean, s.percent)
        out.append((s.mean, f"{name}: mean of {s.column} over {s.n} rows [{label}]", s.percent))
        out.append((s.sd, f"{name}: sample std of {s.column} over {s.n} rows [{label}]", s.percent))
        out.append((s.population_sd, f"{name}: population std of {s.column} over {s.n} rows [{label}]", s.percent))
    items = sorted(means.items())
    for i, ((k1, c1), (m1, pct)) in enumerate(items):
        for (k2, c2), (m2, _) in items[i + 1 :]:
            if c1 == c2 and sum(a != b for a, b in zip(k1, k2)) == 1:
                high, low = (k1, k2) if m1 >= m2 else (k2, k1)
                gap = abs(m1 - m2)
                out.append((gap, f"{name}: mean {c1} [{', '.join(high)}] minus [{', '.join(low)}]", pct))
                out.append((-gap, f"{name}: mean {c1} [{', '.join(low)}] minus [{', '.join(high)}]", pct))
    for p in table.paired:
        pair = f"{p.column}, [{', '.join(p.a)}] minus [{', '.join(p.b)}] over {p.n} seeds"
        if p.sd is not None:
            out.append((p.sd, f"{name}: std of the per-seed differences in {pair}", p.percent))
        if p.se is not None:
            out.append((p.se, f"{name}: standard error of the per-seed differences in {pair}", p.percent))
        if p.ci is not None:
            low, high = p.ci
            reverse = f"{p.column}, [{', '.join(p.b)}] minus [{', '.join(p.a)}] over {p.n} seeds"
            out.append((low, f"{name}: lower end of the 95% CI of {pair}", p.percent))
            out.append((high, f"{name}: upper end of the 95% CI of {pair}", p.percent))
            out.append((-high, f"{name}: lower end of the 95% CI of {reverse}", p.percent))
            out.append((-low, f"{name}: upper end of the 95% CI of {reverse}", p.percent))
    return out


SOURCE_NUM_RE = re.compile(
    r"(?<![\w.])(?<![A-Za-z][-/])[-−+]?\d+(?:,\d{3})*(?:\.\d+)?(?:[eE][-+−]?\d+)?(?![\w])"
)


def source_values(path: Path, name: str, text: str) -> list[tuple[Decimal, str, bool]]:
    """Every value in a source file, with where it is and whether it is marked as a percent.

    CSV and TSV files are read cell by cell: the header row and run columns are skipped, so
    a seed ID or the 20 in "NoisyFood-20" never counts as a result. A % sign after a value,
    or in its column's name, marks it as a percent.
    """
    values: list[tuple[Decimal, str, bool]] = []
    if path.suffix.lower() in (".csv", ".tsv"):
        reader = csv.reader(io.StringIO(text), delimiter="\t" if path.suffix.lower() == ".tsv" else ",")
        header: list[str] | None = None
        for row in reader:
            if header is None:
                if any(cell.strip() and parse_cell(cell)[0] is None for cell in row):
                    header = [h.strip() for h in row]
                    continue
                header = []  # no header row: the first row is data
            for idx, cell in enumerate(row):
                column = header[idx] if idx < len(header) else None
                if column is not None and is_run_column(column):
                    continue
                percent_column = column is not None and bool(PERCENT_HEADER_RE.search(column))
                value, percent = parse_cell(cell)
                if value is not None:
                    values.append((value, f"{name}:{reader.line_num} ({cell.strip()})", percent or percent_column))
                    continue
                for m in SOURCE_NUM_RE.finditer(cell):
                    v = to_decimal(m.group(0))
                    if v is not None:
                        marked = bool(PERCENT_AFTER_RE.match(cell, m.end()))
                        values.append((v, f"{name}:{reader.line_num} ({m.group(0)})", marked or percent_column))
        return values
    for line_no, line in enumerate(text.splitlines(), 1):
        for m in SOURCE_NUM_RE.finditer(line):
            v = to_decimal(m.group(0))
            if v is not None:
                values.append((v, f"{name}:{line_no} ({m.group(0)})", bool(PERCENT_AFTER_RE.match(line, m.end()))))
    return values


@dataclass
class Sources:
    same: dict[str, list[str]]  # every rounding of every source value, with its sign
    from_fraction: dict[str, list[str]]  # fractions (|v| <= 1) times 100, for numbers written as percents
    from_percent: dict[str, list[str]]  # values (|v| <= 100) divided by 100, for percents written as fractions


def number_form(x: Decimal, places: int | None = None, rounding: str = ROUND_HALF_UP) -> str:
    """x as text, exact or rounded to `places` decimals. Zero never carries a sign."""
    text = format(x.normalize(), "f")
    if places is not None:
        try:
            text = str(x.quantize(Decimal(1).scaleb(-places), rounding=rounding))
        except InvalidOperation:
            pass  # too many digits to round: keep the exact form
    return text.lstrip("-") if Decimal(text) == 0 else text


def read_sources(
    paths: list[str], by: list[str] | None = None, compare: list[str] | None = None, measure: list[str] | None = None
) -> tuple[Sources, list[str]]:
    """Map every rounding of every source value to up to three places it comes from."""
    files, warnings = expand(paths, None)
    sources = Sources({}, {}, {})
    by_found: set[str] = set()
    count = 0

    def put(forms: dict[str, list[str]], form: str, where: str) -> None:
        bucket = forms.setdefault(form, [])
        if len(bucket) < 3 and where not in bucket:
            bucket.append(where)

    def add(value: Decimal, where: str, percent: bool = False) -> None:
        put(sources.same, number_form(value), where)
        scales = [(sources.same, value, 0)]
        if abs(value) <= 1 and not percent:  # a value marked as a percent is not a fraction
            scales.append((sources.from_fraction, value * 100, 0))
        if abs(value) <= 100:
            # A percent written as a fraction (84.2 -> 0.842) needs at least two decimals.
            scales.append((sources.from_percent, value / 100, 2))
        for forms, x, first in scales:
            for places in range(first, 5):
                for mode in (ROUND_HALF_UP, ROUND_HALF_EVEN):
                    put(forms, number_form(x, places, mode), where)

    for p, name in files:
        text = p.read_text(encoding="utf-8", errors="replace")
        if p.suffix.lower() in (".csv", ".tsv"):
            table = read_table(text, "\t" if p.suffix.lower() == ".tsv" else ",", by, compare, measure)
            by_found |= table.by_found
            warnings += [f"{name}: {problem}" for problem in table.problems]
            warnings += [f"{name}: {note}" for note in table.notes]
            for value, where, percent in table_aggregates(table, name):
                add(value, where, percent)
        for value, where, percent in source_values(p, name, text):
            count += 1
            if count > MAX_SOURCE_NUMBERS:
                break
            add(value, where, percent)
        if count > MAX_SOURCE_NUMBERS:
            warnings.append(
                f"stopped reading sources after {MAX_SOURCE_NUMBERS} numbers; "
                "pass result tables rather than full training logs"
            )
            break
    given = (by or []) + (compare or []) + (measure or [])
    unknown = sorted({b.strip() for b in given if b.strip() and b.strip().lower() not in by_found})
    if unknown:
        warnings.append(f"--by, --compare or --measure names no column of the source tables: {', '.join(unknown)}")
    return sources, warnings


def match_number(n: Number, sources: Sources) -> tuple[str, str]:
    """The level and the result of matching one manuscript number against the sources.

    The sign counts: -4.7 does not match 4.7. A plain 4.7 may stand for the size of a
    negative source value, as in "4.7 points lower". Source fractions (at most 1) times
    100 match a number written as a percent; any other number they match is a warning,
    because the text does not say it is a percent (a table cell under "(%)" is a common
    case). Source percents (at most 100) divided by 100 match decimals. No other scale
    is tried. A
    number with K, M, B, G or T matches its full value, and a match of the digits alone
    is a warning, because the source does not say the unit.
    """

    def key(x: Decimal) -> str:
        return number_form(x) if n.places > 4 else number_form(x, n.places)

    if n.suffix in SCALE_SUFFIXES:
        power = SCALE_SUFFIXES[n.suffix]
        full = n.value.scaleb(power)
        hit = sources.same.get(number_form(full, max(0, n.places - power)))
        if hit:
            return "info", f"found as {number_form(full)}: {'; '.join(hit)}"
        hit = sources.same.get(key(n.value))
        if hit:
            return "warning", f"unit not checked: the sources have {key(n.value)} without the {n.suffix}: {'; '.join(hit)}"
        return "warning", "not found in sources"
    scales = [("", sources.same, "info")]
    if n.kind == "percent":
        scales.append((" as a fraction ×100", sources.from_fraction, "info"))
    else:
        scales.append((" as a fraction ×100, but the text does not mark it as a percent", sources.from_fraction, "warning"))
    if n.kind == "decimal":
        scales.append((" as a percent ÷100", sources.from_percent, "info"))
    for how, forms, level in scales:
        hit = forms.get(key(n.value))
        if hit:
            return level, f"found{how}: {'; '.join(hit)}"
    if n.value != 0:
        for how, forms, level in scales:
            hit = forms.get(key(-n.value))
            if hit and not n.signed:
                return level, f"found as the size of a negative value{how}: {'; '.join(hit)}"
            if hit:
                return "warning", f"sign differs: the sources have {key(-n.value)}{how}: {'; '.join(hit)}"
    return "warning", "not found in sources"


def check_numbers(
    docs: list[Doc],
    sources: list[str] | None,
    by: list[str] | None = None,
    compare: list[str] | None = None,
    measure: list[str] | None = None,
) -> tuple[list[Item], list[str]]:
    items: list[Item] = []
    warnings: list[str] = []
    found: Sources | None = None
    if sources:
        found, warnings = read_sources(sources, by, compare, measure)
    for doc in docs:
        for n in extract_numbers(doc):
            location = f"{doc.name}:{doc.line_of(n.offset)}"
            context = excerpt(doc.raw, n.offset, n.end)
            if n.kind == "year":
                items.append(Item("numbers", "info", location, f"{n.token} (year?)", context))
                continue
            if found is None or n.value is None:
                items.append(Item("numbers", "info", location, f"{n.token} ({n.kind})", context))
                continue
            level, result = match_number(n, found)
            items.append(Item("numbers", level, location, f"{n.token} ({n.kind}) {result}", context))
    return items, warnings


# --------------------------------------------------------------------------- citations

TEX_CITE_RE = re.compile(
    r"\\([A-Za-z]*[cC]ite[A-Za-z]*)\*?\s*(?:\([^)]*\)\s*){0,2}(?:\[[^\]]*\]\s*){0,2}\{([^}]*)\}"
)
TEX_MORE_KEYS_RE = re.compile(r"\s*(?:\[[^\]]*\]\s*){0,2}\{([^}]*)\}")
NOT_CITATIONS = {"citetext", "citestyle", "setcitestyle"}  # take text or options, not keys
# Pandoc: @key anywhere in the text, -@key, and @{key}. A key starts with a letter, digit
# or _, and may hold internal punctuation. The look-behind leaves out e-mail addresses.
MD_KEY_RE = re.compile(r"(?<![\w@])-?@(?:\{([^{}\n]+)\}|([A-Za-z0-9_](?:[\w:.#$%&+?<>~/-]*\w)?))")


def cited_keys(doc: Doc) -> list[tuple[str, int]]:
    keys: list[tuple[str, int]] = []
    if doc.path.suffix == ".tex":
        pos = 0
        while m := TEX_CITE_RE.search(doc.raw, pos):
            # Resume right after the command name, so that a citation nested in this one's
            # arguments, as in \citetext{see \citealp{x}}, is found too.
            pos = m.end(1)
            if m.group(1).lower() in NOT_CITATIONS:
                continue
            groups = [m.group(2)]
            if m.group(1).lower().endswith("cites"):  # biblatex \cites{a}{b} and its relatives
                more_at = m.end()
                while more := TEX_MORE_KEYS_RE.match(doc.raw, more_at):
                    groups.append(more.group(1))
                    more_at = more.end()
            for group in groups:
                for key in group.split(","):
                    key = key.strip()
                    if key and key != "*":
                        keys.append((key, doc.line_of(m.start())))
    else:
        code = [m.span() for m in re.finditer(r"`[^`\n]*`", doc.raw)]
        text = blank_spans(doc.raw, code + [m.span() for m in URL_RE.finditer(doc.raw)])
        for m in MD_KEY_RE.finditer(text):
            keys.append(((m.group(1) or m.group(2)).strip(), doc.line_of(m.start())))
    return keys


@dataclass
class BibEntry:
    key: str
    kind: str
    fields: dict[str, str]
    location: str


def parse_bib(path: Path, name: str) -> list[BibEntry]:
    text = path.read_text(encoding="utf-8", errors="replace")
    entries = []
    for m in re.finditer(r"@(\w+)\s*([{(])", text):
        kind = m.group(1).lower()
        if kind in ("comment", "string", "preamble"):
            continue
        open_at = m.end() - 1
        if text[open_at] == "(":
            close = text.find(")\n", open_at)
            body = text[open_at + 1 : close if close != -1 else len(text)]
        else:
            end = group_end(text, open_at)
            body = text[open_at + 1 : end - 1 if end != -1 else len(text)]
        key, _, rest = body.partition(",")
        fields: dict[str, str] = {}
        i = 0
        field_re = re.compile(r"\s*([A-Za-z][\w-]*)\s*=\s*")
        while True:
            fm = field_re.search(rest, i)
            if not fm:
                break
            j = fm.end()
            if j < len(rest) and rest[j] == "{":
                end = group_end(rest, j)
                end = end if end != -1 else len(rest)
                value = rest[j + 1 : end - 1]
            elif j < len(rest) and rest[j] == '"':
                end = rest.find('"', j + 1)
                end = end + 1 if end != -1 else len(rest)
                value = rest[j + 1 : end - 1]
            else:
                vm = re.match(r"[^,}\n]*", rest[j:])
                end = j + (vm.end() if vm else 0)
                value = rest[j:end]
            fields[fm.group(1).lower()] = " ".join(value.split())
            i = end
        line = text.count("\n", 0, m.start()) + 1
        entries.append(BibEntry(key.strip(), kind, fields, f"{name}:{line}"))
    return entries


IDENTIFIER_FIELDS = ("doi", "url", "eprint", "arxiv", "isbn", "pmid", "openreview")


def check_cites(docs: list[Doc], bibs: list[str]) -> tuple[list[Item], list[str]]:
    items: list[Item] = []
    files, warnings = expand(bibs, {".bib"})
    entries: list[BibEntry] = []
    for p, name in files:
        entries.extend(parse_bib(p, name))
    by_key: dict[str, list[BibEntry]] = {}
    for e in entries:
        by_key.setdefault(e.key, []).append(e)
    cited: dict[str, list[str]] = {}
    for doc in docs:
        for key, line in cited_keys(doc):
            cited.setdefault(key, []).append(f"{doc.name}:{line}")
    for key, places in sorted(cited.items()):
        if key not in by_key:
            items.append(Item("cites", "error", places[0], f"citation key `{key}` is not in the .bib", f"cited at {', '.join(places)}"))
    for key, group in sorted(by_key.items()):
        if len(group) > 1:
            items.append(Item("cites", "error", group[0].location, f"duplicate .bib key `{key}`", ", ".join(e.location for e in group)))
    titles: dict[str, list[BibEntry]] = {}
    for e in entries:
        t = re.sub(r"[^a-z0-9]", "", e.fields.get("title", "").lower())
        if t:
            titles.setdefault(t, []).append(e)
    for group in titles.values():
        keys = sorted({e.key for e in group})
        if len(keys) > 1:
            items.append(Item("cites", "warning", group[0].location, f"same title under keys {', '.join(keys)}", group[0].fields.get("title", "")))
    for key in sorted(cited):
        for e in by_key.get(key, [])[:1]:
            if not any(f in e.fields and e.fields[f].strip() for f in IDENTIFIER_FIELDS):
                items.append(Item("cites", "warning", e.location, f"`{key}` has no DOI, URL, arXiv ID or ISBN: confirm the source exists", e.fields.get("title", "")))
            note = (e.fields.get("note", "") + " " + e.fields.get("annote", "")).lower()
            if "unverified" in note:
                items.append(Item("cites", "warning", e.location, f"`{key}` is marked unverified", e.fields.get("title", "")))
    for key in sorted(by_key):
        if key not in cited:
            items.append(Item("cites", "info", by_key[key][0].location, f"`{key}` is never cited"))
    if not entries:
        warnings.append("no .bib entries were read")
    return items, warnings


# --------------------------------------------------------------------------- terms and placeholders


def read_terms(lock: Path) -> list[tuple[str, list[str]]]:
    text = lock.read_text(encoding="utf-8", errors="replace")
    section = re.search(r"^##\s*Terms\s*$(.*?)(?=^##\s|\Z)", text, re.M | re.S)
    if not section:
        return []
    terms = []
    for line in section.group(1).splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 2 or not cells[0] or set(cells[0]) <= set("-: "):
            continue
        if cells[0].lower() == "use" and cells[1].lower() == "avoid":
            continue
        avoid = [v.strip() for v in cells[1].split(";") if v.strip() and v.strip() != "-"]
        terms.append((cells[0], avoid))
    return terms


def phrase_re(phrase: str) -> re.Pattern[str]:
    words = [re.escape(w) for w in phrase.split()]
    return re.compile(r"(?<![\w-])" + r"\s+".join(words) + r"(?![\w-])", re.I)


def check_terms(docs: list[Doc], terms: list[tuple[str, list[str]]]) -> list[Item]:
    items = []
    for use, avoid in terms:
        uses = sum(len(phrase_re(use).findall(d.prose)) for d in docs)
        for variant in avoid:
            for doc in docs:
                for m in phrase_re(variant).finditer(doc.prose):
                    items.append(Item("terms", "error", f"{doc.name}:{doc.line_of(m.start())}", f"`{m.group(0)}`: the lock says use `{use}` ({uses} uses)", excerpt(doc.prose, m.start(), m.end())))
    return items


PLACEHOLDER_RE = re.compile(
    r"\[(?:CITE|EVIDENCE|NUMBER|TODO)\b[^\]\n]*\]|\\todo\b|\bTODO\b|\bTBD\b|\bXXX\b|\?\?"
    r"|\\cite[a-z]*\{\s*\}|\\ref\{\s*\}"
)


def check_placeholders(docs: list[Doc]) -> list[Item]:
    items = []
    for doc in docs:
        for m in PLACEHOLDER_RE.finditer(doc.raw):
            items.append(Item("placeholders", "error", f"{doc.name}:{doc.line_of(m.start())}", f"`{m.group(0)}` is still open", excerpt(doc.raw, m.start(), m.end())))
    return items


# --------------------------------------------------------------------------- flags

ABBREVIATIONS = {
    "e.g", "i.e", "al", "fig", "figs", "eq", "eqs", "sec", "secs", "tab", "vs", "cf",
    "approx", "resp", "w.r.t", "no", "etc", "ref", "refs", "ch", "app", "alg", "dr",
    "prof", "st", "jr", "sr", "et", "viz", "ca", "ibid", "op", "pp", "vol",
}


def split_sentences(text: str, start: int, end: int) -> list[tuple[int, int]]:
    sentences = []
    begin = start

    def add(a: int, b: int) -> None:
        segment = text[a:b]
        if segment.strip():
            sentences.append((a + len(segment) - len(segment.lstrip()), b))

    for m in re.finditer(r"[.!?](?=\s+[A-Z0-9(\[\"'`\\])", text[start:end]):
        cut = start + m.end()
        word = re.search(r"([A-Za-z][A-Za-z.]*)\.?$", text[begin:cut])
        token = word.group(1).rstrip(".").lower() if word else ""
        if token in ABBREVIATIONS or (len(token) == 1 and token.isalpha()):
            continue
        add(begin, cut)
        begin = cut
    add(begin, end)
    return sentences


STRUCTURAL_RE = re.compile(
    r"^\s*(\\(section|subsection|subsubsection|paragraph|chapter|part|item|caption|begin|end)\b|#)"
)


def paragraphs(doc: Doc) -> list[tuple[int, int]]:
    spans = []
    start = None
    lines = doc.raw.split("\n")
    for idx, line in enumerate(lines):
        offset = doc.line_starts[idx]
        boundary = not line.strip() or STRUCTURAL_RE.match(line)
        if boundary:
            if start is not None:
                spans.append((start, offset))
                start = None
            if line.strip() and STRUCTURAL_RE.match(line):
                spans.append((offset, offset + len(line)))
        elif start is None:
            start = offset
    if start is not None:
        spans.append((start, len(doc.raw)))
    return spans


def words(text: str) -> list[str]:
    return re.findall(r"[A-Za-z0-9][\w'’-]*|\[math\]|\bM\b", text)


LEXICON = [
    ("U2", "evaluative word", re.compile(
        r"\b(novel|effective(?:ly|ness)?|powerful|comprehensive)\b", re.I)),
    ("U3", "overclaim", re.compile(
        r"\b(significant(?:ly)?|robust(?:ly|ness)?|superior(?:ity)?|state[- ]of[- ]the[- ]art|SOTA|"
        r"(?:the|is|are) first|first to|always|never|consistently|clearly|obviously|guarantee[sd]?|"
        r"prove[sdn]?|remarkabl[ey]|dramatic(?:ally)?|substantial(?:ly)?|outperform(?:s|ed|ing)?|"
        r"unprecedented|(?:the )?best|perfect(?:ly)?|completely|solve[sd]?)\b", re.I)),
    ("U8", "AI-style wording", re.compile(
        r"\b(delv(?:e|es|ing)|pivotal|crucial(?:ly)?|landscape|realm|tapestry|underscor(?:e|es|ed|ing)|"
        r"showcas(?:e|es|ed|ing)|leverag(?:e|es|ed|ing)|harness(?:es|ed|ing)?|seamless(?:ly)?|"
        r"pav(?:e|es|ed|ing) the way|myriad|plethora|plays? an? (?:vital|crucial|pivotal|key|significant|important) role|"
        r"it is (?:worth noting|important to note|noteworthy)|intricate|meticulous(?:ly)?|endeavou?r|embark|"
        r"holistic|synerg(?:y|istic)|cutting[- ]edge|groundbreaking|game[- ]changer|unlock(?:s|ed|ing)?|"
        r"empower(?:s|ed|ing)?|foster(?:s|ed|ing)?|vibrant|testament|garner(?:s|ed)?|"
        r"in today's|ever[- ]evolving|rapidly evolving|paradigm shift|"
        r"serves? as|stands? as|boasts?|"
        r"substrate|wedge|nexus|scaffolding|north star|flywheel|ratchet|"
        r"open(?:s|ed|ing)? (?:up )?new (?:avenues|directions|possibilities|horizons|doors))\b", re.I)),
    ("U10", "stacked hedge", re.compile(
        r"\b((?:may|might|could|can) (?:potentially|possibly|perhaps|conceivably)|potentially (?:may|might|could)|"
        r"(?:seems|appears) to (?:potentially|possibly) (?:suggest|indicate))\b", re.I)),
    ("U11", "action buried in a noun", re.compile(
        r"\b((?:perform|conduct|carry out|make|achieve|provide|give)(?:s|ed|ing)? (?:an? |the )?"
        r"(?:\w+ )?\w+(?:tion|ment|sis|ance|ence|son))\b", re.I)),
    ("U14", "signposting filler", re.compile(
        r"\b(in this (?:section|paper|work|chapter|subsection),? we (?:will )?(?:first )?"
        r"(?:describe|present|introduce|discuss|explain|detail|provide|outline))\b", re.I)),
]
OPENER_U4 = re.compile(
    r"^\s*(Therefore|Thus|Hence|Consequently|Accordingly|As a result|This (?:shows|demonstrates|proves|confirms|indicates) that)\b"
)
OPENER_U8 = re.compile(r"^\s*(Notably|Importantly|Interestingly|Moreover|Furthermore|Additionally|Crucially|Overall|In conclusion)\b")
TRAILING_ING = re.compile(
    r",\s+(highlighting|demonstrating|showcasing|underscoring|emphasizing|emphasising|indicating|"
    r"reflecting|ensuring|confirming|validating|revealing|illustrating|signifying)\b[^.]*[.!?]?\s*$", re.I
)
VAGUE_ATTRIBUTION = re.compile(
    r"\b((?:recent|previous|prior|many|several|some|numerous|existing|extensive) "
    r"(?:studies|works|methods|research|papers|approaches|literature)(?: \w+){0,3} "
    r"(?:have |has )?(?:shown|demonstrated|found|suggested|reported|revealed|proven))\b"
    r"|\b(it is (?:widely|well|generally|commonly) (?:known|believed|accepted|recognized))\b",
    re.I,
)


def check_flags(docs: list[Doc]) -> list[Item]:
    items = []
    for doc in docs:
        for p_start, p_end in paragraphs(doc):
            sentences = split_sentences(doc.prose, p_start, p_end)
            texts = [" ".join(doc.prose[s:e].split()) for s, e in sentences]
            for (s, e), sentence in zip(sentences, texts):
                if not sentence:
                    continue
                location = f"{doc.name}:{doc.line_of(s)}"
                short = sentence if len(sentence) <= 160 else sentence[:157] + "…"
                seen: set[tuple[str, str]] = set()
                trailing = TRAILING_ING.search(sentence)
                if trailing:
                    seen.add(("U8", trailing.group(1).lower()))
                    items.append(Item("flags", "warning", location, f"U8 trailing -ing phrase: `{trailing.group(1)}`", short))
                opener = OPENER_U8.match(sentence)
                if opener:
                    seen.add(("U8", opener.group(1).lower()))
                    items.append(Item("flags", "warning", location, f"U8 filler opener: `{opener.group(1)}`", short))
                for rule, label, pattern in LEXICON:
                    for m in pattern.finditer(sentence):
                        if (rule, m.group(0).lower()) in seen:
                            continue
                        seen.add((rule, m.group(0).lower()))
                        items.append(Item("flags", "warning", location, f"{rule} {label}: `{m.group(0)}`", short))
                if OPENER_U4.match(sentence):
                    items.append(Item("flags", "warning", location, f"U4 connective: `{OPENER_U4.match(sentence).group(1)}`", short))
                vague = VAGUE_ATTRIBUTION.search(sentence)
                if vague and not re.search(r"\\[A-Za-z]*cite|\[@|@\w", doc.raw[s:e]):
                    items.append(Item("flags", "warning", location, f"U9 attribution without a citation: `{vague.group(0)}`", short))
            counts = [len(words(t)) for t in texts if t]
            if len(counts) >= 4:
                mean = statistics.mean(counts)
                spread = statistics.pstdev(counts)
                if mean >= 8 and spread / mean < 0.2:
                    location = f"{doc.name}:{doc.line_of(p_start)}"
                    items.append(Item("flags", "warning", location, f"U7 even sentence lengths: {', '.join(map(str, counts))} words", texts[0][:120]))
            kept = [(span, t) for span, t in zip(sentences, texts) if t]
            openers = [(words(t) or [""])[0].lower() for _, t in kept]
            run = 1
            for k in range(1, len(openers)):
                run = run + 1 if openers[k] and openers[k] == openers[k - 1] else 1
                if run == 3:
                    location = f"{doc.name}:{doc.line_of(kept[k][0][0])}"
                    items.append(Item("flags", "warning", location, f"U7 three or more sentences in a row open with `{openers[k]}`", kept[k][1][:120]))
    return items


# --------------------------------------------------------------------------- gate


HEADER_RE = re.compile(r"^\s*(status|version|approved|lock_version|confirmed|hash)\s*:\s*(.*?)\s*$")
QUOTED = r"(?:\".+\"|“.+”|「.+」)"
RECORD_RE = re.compile(r"^\d{4}-\d{2}-\d{2},\s*v(\d+),\s*(" + QUOTED + r")$")
# How an approver names a version: v2, V2, ver. 2, version 2, 2版, 第2版, バージョン2.
VERSION_WORD_RE = re.compile(r"(?i)(?<![a-z])v(?:er(?:sion)?)?\.?\s*(\d+)(?!\d)|第?\s*(\d+)\s*版|バージョン\s*(\d+)")
LOCK_BASIS = ("claims.md", "evidence.md")  # write takes wording and numbers from these
RECORDS_HASHES = ("story-lock.md", "outline.md")  # a lock's hash cannot cover these
SCOPE_LINE_RE = re.compile(r"^\s*(?:[-*]\s*)?(sections|claims)\s*:\s*(.*?)\s*$", re.I)


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def normalized(text: str) -> str:
    """Text without HTML comments, trailing spaces or surrounding blank lines."""
    text = re.sub(r"<!--.*?-->", "", text.replace("\r\n", "\n"), flags=re.S)
    return "\n".join(line.rstrip() for line in text.split("\n")).strip()


def split_header(text: str) -> tuple[dict[str, str], str]:
    """Split a lock or outline into its header fields and the body that the hash covers.

    Header fields are the first occurrence of each key in the first 40 lines. HTML
    comments are ignored. Recording the approval changes only header lines, so it
    leaves the hash unchanged; any edit to the body changes it.
    """
    header: dict[str, str] = {}
    body: list[str] = []
    for i, line in enumerate(normalized(text).split("\n")):
        m = HEADER_RE.match(line) if i < 40 else None
        if m and m.group(1) not in header:
            header[m.group(1)] = m.group(2)
        else:
            body.append(line)
    return header, "\n".join(body).strip()


def same_file(p: Path, q: Path) -> bool:
    """Do two paths name one file? This holds across case on case-insensitive file systems
    and across links."""
    try:
        return p.exists() and q.exists() and p.samefile(q)
    except OSError:
        return False


TABLE_SEPARATOR_RE = re.compile(r"^\|?\s*:?-{3,}:?\s*(?:\|\s*:?-{3,}:?\s*)*\|?$")
PATH_EXTENSION_RE = re.compile(r"\.[A-Za-z][A-Za-z0-9]{0,7}$")
LINE_SUFFIX_RE = re.compile(r":\d+(?:-\d+)?$")
EDGE_PUNCTUATION = "()[]{}<>\"'.,;:"
RUN_HEADING_RE = re.compile(r"^##\s+(\d{4}-\d{2}-\d{2})\b.*$", re.M)


def table_rows(text: str) -> list[tuple[dict[str, str], int]]:
    """The rows of every Markdown table in text, keyed by lowercased header, with line numbers."""

    def cells(line: str) -> list[str]:
        return [c.strip() for c in re.split(r"(?<!\\)\|", line.strip().strip("|"))]

    lines = text.splitlines()
    out: list[tuple[dict[str, str], int]] = []
    i = 0
    while i < len(lines):
        if lines[i].lstrip().startswith("|") and i + 1 < len(lines) and TABLE_SEPARATOR_RE.match(lines[i + 1].strip()):
            header = [h.lower() for h in cells(lines[i])]
            i += 2
            while i < len(lines) and lines[i].lstrip().startswith("|"):
                out.append((dict(zip(header, cells(lines[i]))), i + 1))
                i += 1
        else:
            i += 1
    return out


def source_paths(cell: str) -> list[str]:
    """The parts of a Source cell that name files: backticked paths, and words with a slash
    or a file extension. URLs, DOIs, labels such as "Table 2" and citation keys are not."""
    found = [q.strip() for q in re.findall(r"`([^`]+)`", cell)]
    for word in re.split(r"[\s;,]+", re.sub(r"`[^`]*`", " ", cell)):
        bare = LINE_SUFFIX_RE.sub("", word.strip(EDGE_PUNCTUATION))
        if not bare or "://" in word or re.match(r"(?i)^(?:doi:|10\.\d{4,9}/)", bare):
            continue
        if "/" in bare or PATH_EXTENSION_RE.search(bare):
            found.append(word)
    return found


def resolve_source(word: str, root: Path) -> tuple[Path | None, str]:
    """A Source reference as a file, or None and why not. A `:line` suffix is dropped, and
    so is punctuation around the path when the path as written does not exist."""
    tries = list(dict.fromkeys([LINE_SUFFIX_RE.sub("", word), LINE_SUFFIX_RE.sub("", word.strip(EDGE_PUNCTUATION))]))
    for candidate in tries:
        path = Path(candidate).expanduser()
        path = path if path.is_absolute() else root / path
        try:
            if path.is_file():
                return path.resolve(), ""
            if path.is_dir():
                return None, f"`{candidate}` is a folder: name the files in it"
        except (OSError, ValueError):
            continue
    return None, f"`{tries[-1]}` is not a file"


def source_files(evidence: Path) -> tuple[list[tuple[str, Path]], list[str]]:
    """The files named in the Source column of evidence.md, and the references there that
    the lock's hash cannot cover. Paths are relative to the paper project root, the folder
    that holds .paper-stack, or absolute. A file inside .paper-stack counts like any other,
    except two: claims.md and evidence.md are covered anyway, and story-lock.md and
    outline.md cannot be sources, because they record hashes that would then have to
    cover themselves."""
    root = evidence.parent.parent
    work = evidence.parent
    rows = table_rows(read_text(evidence))
    if not any("source" in row for row, _ in rows):
        return [], ["evidence.md has no table with a Source column"]
    found: dict[str, Path] = {}
    problems: list[str] = []
    for row, line_no in rows:
        where = row.get("id") or f"line {line_no}"
        for word in source_paths(row.get("source", "")):
            path, why = resolve_source(word, root)
            if path is None:
                problems.append(f"{where}: {why}")
                continue
            if any(same_file(path, work / name) for name in LOCK_BASIS):
                continue
            if any(same_file(path, work / name) for name in RECORDS_HASHES):
                problems.append(f"{where}: `{word}` records the approval hashes, so it cannot be evidence: name the results it rests on")
                continue
            try:
                name = path.relative_to(root.resolve()).as_posix()
            except ValueError:
                name = str(path)
            found[name] = path
    return sorted(found.items()), problems


def latest_run_scope(text: str) -> tuple[Scope | None, str]:
    """The Scope of the latest run in interrogation.md (the latest `## YYYY-MM-DD` heading,
    and the last of several on that date), or None and why."""
    runs = list(RUN_HEADING_RE.finditer(text))
    if not runs:
        return None, "interrogation.md has no run heading of the form `## YYYY-MM-DD`"
    latest = max(range(len(runs)), key=lambda i: (runs[i].group(1), i))
    start = runs[latest].end()
    following = re.search(r"^##\s", text[start:], re.M)
    scope = read_scope(text[start : start + following.start()] if following else text[start:])
    if scope is None:
        heading = runs[latest].group(0).lstrip("#").strip()
        return None, f"the latest run in interrogation.md ({heading}) has no Scope section with `Sections:` and `Claims:` lines"
    return scope, ""


def text_digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def file_digest(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def cited_files(evidence: Path) -> list[tuple[str, Path]]:
    """The files that the Source column of evidence.md names, as (name, path)."""
    return source_files(evidence)[0]


def lock_basis(lock: Path) -> list[tuple[str, str]] | None:
    """What an approval covers, as (name, sha256): the lock's body, claims.md, evidence.md
    and every file evidence.md cites. None when claims.md or evidence.md is missing.

    write takes its wording from claims.md and its numbers from evidence.md and the files
    it cites, so an approval covers them as they were when the lock was proposed.
    """
    parts = [("story-lock.md", text_digest(split_header(read_text(lock))[1]))]
    for name in LOCK_BASIS:
        path = lock.parent / name
        if not path.is_file():
            return None
        parts.append((name, text_digest(normalized(read_text(path)))))
    parts += [(name, file_digest(path)) for name, path in cited_files(lock.parent / "evidence.md")]
    return parts


def lock_hash(lock: Path) -> str | None:
    """The value to record in the lock's `hash:` field.

    The first word is one hash over the whole basis; the gate compares only that. The list
    in brackets gives a short hash per file, so that the gate can name what changed.
    """
    parts = lock_basis(lock)
    if parts is None:
        return None
    combined = text_digest("\n".join(f"{name}\0{digest}" for name, digest in parts))[:16]
    return f"{combined} ({'; '.join(f'{name} {digest[:8]}' for name, digest in parts)})"


def outline_hash(outline: Path) -> str | None:
    """The value to record in the outline's `hash:` field, or None when the lock next to it
    has no recorded hash.

    One hash covers the outline's body and the recorded hash of the lock it was made for,
    so a confirmed outline cannot pass for another lock with the same version number. The
    brackets give each part, so that the gate can say which one changed.
    """
    lock = outline.parent / "story-lock.md"
    made_for = split_header(read_text(lock))[0].get("hash", "").split(" ", 1)[0] if lock.is_file() else ""
    if not re.fullmatch(r"[0-9a-f]{16}", made_for):
        return None
    body = text_digest(split_header(read_text(outline))[1])
    combined = text_digest(f"outline.md\0{body}\nstory-lock.md\0{made_for}")[:16]
    return f"{combined} (outline.md {body[:8]}; story-lock.md {made_for})"


def basis_parts(value: str) -> dict[str, str]:
    """The per-file short hashes in brackets after a lock hash."""
    m = re.search(r"\((.*)\)\s*$", value)
    parts: dict[str, str] = {}
    for item in m.group(1).split("; ") if m else []:
        name, _, digest = item.rpartition(" ")
        if name:
            parts[name] = digest
    return parts


@dataclass
class Scope:
    sections: list[str] | None  # None means every section
    claims: list[str] | None  # None means every claim


SCOPE_HEADING_RE = re.compile(r"^#{2,3}\s+Scope\s*$", re.M | re.I)


def read_scope(text: str) -> Scope | None:
    """The first Scope section in text, or None when it is missing or incomplete."""
    heading = SCOPE_HEADING_RE.search(text)
    if not heading:
        return None
    rest = text[heading.end() :]
    following = re.search(r"^#{1,3}\s", rest, re.M)
    fields: dict[str, str] = {}
    for line in rest[: following.start() if following else len(rest)].split("\n"):
        m = SCOPE_LINE_RE.match(line)
        if m and m.group(1).lower() not in fields:
            fields[m.group(1).lower()] = m.group(2)
    if set(fields) != {"sections", "claims"}:
        return None
    sections = None if fields["sections"].lower() == "all" else [s.strip() for s in re.split(r"[,;]", fields["sections"]) if s.strip()]
    claims = None if fields["claims"].lower() == "all" else re.findall(r"\bC\d+\b", fields["claims"])
    if sections == [] or claims == []:
        return None
    return Scope(sections, claims)


def scope_excess(inner: Scope, outer: Scope) -> list[str]:
    """What `inner` covers beyond `outer`."""
    out: list[str] = []
    if outer.sections is not None:
        if inner.sections is None:
            out.append(f"all sections, not only {', '.join(outer.sections)}")
        else:
            out += [s for s in inner.sections if not any(same_name(s, o) for o in outer.sections)]
    if outer.claims is not None:
        if inner.claims is None:
            out.append(f"all claims, not only {', '.join(outer.claims)}")
        else:
            out += [c for c in inner.claims if c not in outer.claims]
    return out


def proposal_problem(lock: Path) -> str | None:
    """Why a lock cannot be proposed as written: its Scope is missing, the Source column of
    evidence.md names files that do not exist, or the lock covers more than the latest
    interrogate run attacked."""
    scope = read_scope(split_header(read_text(lock))[1])
    if scope is None:
        return "the lock has no Scope section with `Sections:` and `Claims:` lines (`all` for a full lock)"
    _, unresolved = source_files(lock.parent / "evidence.md")
    if unresolved:
        listed = "; ".join(unresolved[:5]) + ("; ..." if len(unresolved) > 5 else "")
        return f"evidence.md's Source column names what is not a file: {listed}. Fix the paths, or write labels that are not file names"
    interrogation = lock.parent / "interrogation.md"
    if not interrogation.is_file():
        return (
            "interrogation.md is missing: a lock may cover only what an interrogate run attacked, "
            "and each run records its Scope there"
        )
    checked, problem = latest_run_scope(read_text(interrogation))
    if checked is None:
        return problem
    excess = scope_excess(scope, checked)
    if excess:
        return (
            f"the lock's Scope goes beyond what the latest interrogate run attacked ({describe_scope(checked)}): "
            f"{'; '.join(excess)}. Run interrogate on that part, or narrow the lock's Scope"
        )
    return None


def named_versions(words: str) -> set[int]:
    return {int(next(g for g in m.groups() if g)) for m in VERSION_WORD_RE.finditer(words)}



def same_name(a: str, b: str) -> bool:
    return " ".join(a.lower().split()) == " ".join(b.lower().split())


def record_problem(what: str, value: str, version: str) -> str | None:
    """Is `value` a record of the approver's words for this version?"""
    record = RECORD_RE.match(value)
    if not record:
        return f'the {what} is not recorded in the form `YYYY-MM-DD, v{version}, "<the approver\'s words>"`'
    if record.group(1) != version:
        return f"the {what} is for version {record.group(1)}, but the lock is version {version}: ask the approver about version {version}"
    named = named_versions(record.group(2))
    if not named:
        return (
            f"the approver's words {record.group(2)} do not name a version: ask them to answer "
            f'with the version, as in "Approve v{version}" or "v{version} で確定"'
        )
    if named != {int(version)}:
        listed = ", ".join(str(v) for v in sorted(named))
        return f"the approver's words {record.group(2)} name version {listed}, not {version}: ask them again"
    return None


def run_gate(directory: Path, lock_only: bool, section: str | None = None) -> tuple[bool, list[str]]:
    lock = directory / "story-lock.md"
    if not lock.is_file():
        return False, [f"{lock} does not exist: run architect, then interrogate, which proposes the lock"]
    head, body = split_header(read_text(lock))
    version = head.get("version", "")
    if not version.isdigit():
        return False, [f"story-lock version `{version or 'missing'}` is not a number"]
    if head.get("status", "").lower() != "approved":
        return False, [
            f"story-lock status is `{head.get('status', 'missing')}`, not `approved`: "
            f"ask the approver to approve version {version} in plain text"
        ]
    problem = record_problem("story-lock approval", head.get("approved", ""), version)
    if problem:
        return False, [problem]
    scope = read_scope(body)
    if scope is None:
        return False, [
            "story-lock has no Scope section with `Sections:` and `Claims:` lines (`all` for a full lock): "
            "make a new version with one and ask the approver again"
        ]
    missing = [name for name in LOCK_BASIS if not (directory / name).is_file()]
    if missing:
        return False, [f"{' and '.join(missing)} missing: the approval covers them. Restore them, or run architect and propose a new version"]
    recorded = head.get("hash", "")
    current = lock_hash(lock) or ""
    if recorded.split(" ", 1)[0] != current.split(" ", 1)[0]:
        old, new = basis_parts(recorded), basis_parts(current)
        changed = [name for name in sorted(set(old) | set(new)) if old.get(name) != new.get(name)] if old else []
        what = ", ".join(changed) if changed else "story-lock.md, claims.md, evidence.md or a file that evidence.md cites"
        return False, [
            f"{what} changed after version {version} was proposed: make a new version (status proposed, "
            "version + 1, its own hash), tell the approver what changed, and ask again"
        ]
    reasons: list[str] = []
    if section is not None and scope.sections is not None and not any(same_name(section, s) for s in scope.sections):
        reasons.append(
            f"the lock covers only {', '.join(scope.sections)}, not `{section}`: a new lock version must "
            "cover it, after interrogate has checked it"
        )
    if lock_only:
        return not reasons, reasons
    outline = directory / "outline.md"
    if not outline.is_file():
        return False, reasons + [f"{outline} does not exist: run outline"]
    outline_raw = read_text(outline)
    oh, obody = split_header(outline_raw)
    if oh.get("lock_version", "") != version:
        return False, reasons + [
            f"outline was made for lock version `{oh.get('lock_version', 'missing')}`, but the lock is version "
            f"`{version}`: run outline again and get it confirmed. Do not edit lock_version by hand"
        ]
    if oh.get("status", "").lower() != "confirmed":
        return False, reasons + [f"outline status is `{oh.get('status', 'missing')}`, not `confirmed`: ask the approver to confirm it"]
    problem = record_problem("outline confirmation", oh.get("confirmed", ""), version)
    if problem:
        return False, reasons + [problem]
    presented, now = oh.get("hash", ""), outline_hash(outline) or ""
    if presented.split(" ", 1)[0] != now.split(" ", 1)[0]:
        made_for = basis_parts(presented).get("story-lock.md")
        if made_for and made_for != basis_parts(now).get("story-lock.md"):
            return False, reasons + [
                f"outline.md was made for another lock (hash {made_for}), not this version {version} "
                f"(hash {recorded.split(' ', 1)[0]}): run outline again for this lock and get it confirmed"
            ]
        return False, reasons + [
            "outline does not match the hash recorded when it was presented for confirmation: set status "
            "to draft, present it again with its new hash, and ask the approver to confirm it"
        ]
    planned = re.findall(r"^##\s+Paragraphs\s*:\s*(.+?)\s*$", obody, re.M | re.I)
    if scope.sections is not None:
        outside = [p for p in planned if not any(same_name(p, s) for s in scope.sections)]
        if outside:
            reasons.append(
                f"outline.md plans {', '.join(outside)}, outside the lock's scope ({', '.join(scope.sections)}): "
                "run outline again within the scope"
            )
        if section is None:
            reasons.append(f"this lock covers only {', '.join(scope.sections)}: name the section to write with --section")
    if scope.claims is not None:
        extra = sorted(set(re.findall(r"\bC\d+\b", obody)) - set(scope.claims), key=lambda c: int(c[1:]))
        if extra:
            reasons.append(f"outline.md uses {', '.join(extra)}, outside the lock's scope ({', '.join(scope.claims)})")
    if section is not None and not any(same_name(section, p) for p in planned):
        reasons.append(
            f"outline.md has no `## Paragraphs: {section}` table (it has: {', '.join(planned) or 'none'}): "
            "run outline for that section"
        )
    skel_errors = [i.message for i in outline_skeleton_issues(outline_raw, target_section=section) if i.level == "error"]
    reasons.extend(skel_errors)
    return not reasons, reasons


def describe_scope(scope: Scope) -> str:
    sections = "all" if scope.sections is None else ", ".join(scope.sections)
    claims = "all" if scope.claims is None else ", ".join(scope.claims)
    return f"Scope: sections {sections}; claims {claims}"


# --------------------------------------------------------------------------- state lint, status, macros

VALID_CLAIM_STATUSES = {"supported", "to-confirm", "insufficient", "untested", "contradicted"}
BLOCKED_CLAIM_STATUSES = {"to-confirm", "untested", "contradicted"}
CLAIM_ID_RE = re.compile(r"\bC\d+\b")
FINDING_HEADING_RE = re.compile(r"^###\s+(F\d+)\b.*$", re.M)
EVIDENCE_LINE_RE = re.compile(r"^\s*-\s*Evidence\s*:\s*(.*?)\s*$", re.M | re.I)


def md_sections_with_lines(text: str) -> list[tuple[str, str, int]]:
    """Split markdown text by `## Heading` into [(original_heading, raw_body, body_start_line_1based)]."""
    matches = list(re.finditer(r"^##\s+(.+?)\s*$", text, re.M))
    out: list[tuple[str, str, int]] = []
    for i, m in enumerate(matches):
        heading = m.group(1).strip()
        start = m.end()
        if start < len(text) and text[start] == "\r":
            start += 1
        if start < len(text) and text[start] == "\n":
            start += 1
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        start_line = text[:start].count("\n") + 1
        out.append((heading, text[start:end], start_line))
    return out


def md_sections(text: str) -> dict[str, str]:
    """Split markdown text by `## Heading` into {lowercased heading: body}."""
    return {heading.lower(): body.strip() for heading, body, _ in md_sections_with_lines(text)}


def parse_claims(claims_path: Path) -> tuple[dict[str, dict[str, str]], list[tuple[dict[str, str], int]]]:
    if not claims_path.is_file():
        return {}, []
    rows = table_rows(read_text(claims_path))
    by_id: dict[str, dict[str, str]] = {}
    for row, _ in rows:
        cid = row.get("id", "").strip()
        if cid and CLAIM_ID_RE.fullmatch(cid):
            by_id[cid] = row
    return by_id, rows


def is_empty_cell(value: str) -> bool:
    return value.strip().lower() in ("", "-", "—", "none", "tbd", "n/a")


def lint_state(directory: Path) -> list[Item]:
    """Structural checks across .paper-stack/ files."""
    items: list[Item] = []
    if not directory.is_dir():
        return [Item("lint-state", "warning", str(directory), "work folder does not exist yet (run architect first)")]

    claims_path = directory / "claims.md"
    claims_by_id, claim_rows = parse_claims(claims_path)
    for row, line_no in claim_rows:
        cid = row.get("id", "").strip()
        if not cid or not CLAIM_ID_RE.fullmatch(cid):
            continue
        status_raw = row.get("status", "").strip().lower()
        loc = f"claims.md:{line_no}"
        if status_raw.startswith("retired:"):
            continue
        if status_raw not in VALID_CLAIM_STATUSES:
            items.append(Item("lint-state", "warning", loc, f"{cid} has unknown status `{row.get('status', '').strip()}`"))
            continue
        if status_raw == "supported" and is_empty_cell(row.get("evidence", "")):
            items.append(Item("lint-state", "error", loc, f"{cid} is `supported` but has no Evidence ID"))
        if status_raw == "insufficient" and is_empty_cell(row.get("allowed wording", "")):
            items.append(
                Item(
                    "lint-state",
                    "error",
                    loc,
                    f"{cid} is `insufficient` but `Allowed wording` is empty: agree on narrowed wording before locking or writing",
                )
            )

    lock_path = directory / "story-lock.md"
    lock_contrib_claims: set[str] = set()
    if lock_path.is_file():
        _, body = split_header(read_text(lock_path))
        secs = md_sections(body)
        if claims_by_id:
            for sec_name in ("spine", "threads", "contributions"):
                sec_body = secs.get(sec_name, "")
                if not sec_body:
                    continue
                used = sorted(set(CLAIM_ID_RE.findall(sec_body)), key=lambda c: int(c[1:]))
                if sec_name == "contributions":
                    lock_contrib_claims.update(used)
                for cid in used:
                    row = claims_by_id.get(cid)
                    if row is None:
                        items.append(Item("lint-state", "error", "story-lock.md", f"`## {sec_name.title()}` references `{cid}`, which is missing from claims.md"))
                        continue
                    st = row.get("status", "").strip().lower()
                    if st in BLOCKED_CLAIM_STATUSES or st.startswith("retired:"):
                        items.append(
                            Item(
                                "lint-state",
                                "error",
                                "story-lock.md",
                                f"`## {sec_name.title()}` uses `{cid}` whose status in claims.md is `{st}`: drop, confirm, or narrow it before locking",
                            )
                        )
        threads_body = secs.get("threads", "")
        if threads_body:
            t_rows = [r for r, _ in table_rows(threads_body) if any(v.strip() for v in r.values())]
            if len(t_rows) >= 3:
                items.append(
                    Item(
                        "lint-state",
                        "warning",
                        "story-lock.md",
                        f"Threads table has {len(t_rows)} threads: a short paper should run on 1 or 2 connected threads (ok for a multi-chapter thesis)",
                    )
                )

    outline_path = directory / "outline.md"
    if outline_path.is_file():
        outline_raw = read_text(outline_path)
        _, obody = split_header(outline_raw)
        if claims_by_id:
            for cid in sorted(set(CLAIM_ID_RE.findall(obody)), key=lambda c: int(c[1:])):
                row = claims_by_id.get(cid)
                if row is None:
                    items.append(Item("lint-state", "error", "outline.md", f"outline.md references `{cid}`, which is missing from claims.md"))
                    continue
                st = row.get("status", "").strip().lower()
                if st in BLOCKED_CLAIM_STATUSES or st.startswith("retired:"):
                    items.append(
                        Item(
                            "lint-state",
                            "error",
                            "outline.md",
                            f"outline.md uses `{cid}` whose status in claims.md is `{st}`",
                        )
                    )
        if lock_contrib_claims:
            para_claims: set[str] = set()
            for heading, sec_body in md_sections(obody).items():
                if heading.startswith("paragraphs:"):
                    para_claims.update(CLAIM_ID_RE.findall(sec_body))
            missing_contrib = sorted(lock_contrib_claims - para_claims, key=lambda c: int(c[1:]))
            if missing_contrib:
                items.append(
                    Item(
                        "lint-state",
                        "warning",
                        "outline.md",
                        f"Contribution claim(s) not mapped to any `## Paragraphs:` table: {', '.join(missing_contrib)}",
                    )
                )
        items.extend(outline_skeleton_issues(outline_raw))

    report_files: list[Path] = []
    if (directory / "interrogation.md").is_file():
        report_files.append(directory / "interrogation.md")
    for sub_dir in ("audits", "verify", "reviews"):
        d = directory / sub_dir
        if d.is_dir():
            report_files.extend(sorted(d.glob("*.md")))
    for rpath in report_files:
        text = read_text(rpath)
        rel = rpath.relative_to(directory).as_posix()
        matches = list(FINDING_HEADING_RE.finditer(text))
        for m in matches:
            fid = m.group(1)
            start = m.end()
            next_h = re.search(r"^#{2,3}\s+", text[start:], re.M)
            block = text[start : start + next_h.start()] if next_h else text[start:]
            ev = EVIDENCE_LINE_RE.search(block)
            line_no = text.count("\n", 0, m.start()) + 1
            if ev is None or is_empty_cell(ev.group(1)):
                items.append(
                    Item(
                        "lint-state",
                        "error",
                        f"{rel}:{line_no}",
                        f"{fid} has no checkable `- Evidence:` line: drop it or move it to Questions for the researcher",
                    )
                )
    return items



# --------------------------------------------------------------------------- logic skeleton, pack-context, leakage, flow

VALID_ZOOM_LEVELS = {"l1", "l2", "l3", "l4"}
NO_L4_SECTIONS = {"abstract", "introduction", "intro", "related work", "related works"}

RESULTS_ROLE = (
    "Answer each thread's question with controlled comparisons, variance, and limiting results. Tables hold the exact numbers; "
    "each paragraph opens with the question or the finding, gives the key delta at 1-decimal precision, and closes with the "
    "'So what?': what the result confirms, narrows, or refutes."
)
RESULTS_FORBIDDEN = (
    "Reciting table cells in prose (5+ numbers in one sentence, percentages or scores with 2+ decimal places); numeric paragraphs "
    "without an interpretation; re-explaining Method internals (use at most a one-clause reminder pointing to the Method section)."
)
SECTION_CONTRACTS: dict[str, dict[str, object]] = {
    "abstract": {
        "max_zoom": "L3",
        "isolate": True,
        "role": "Walk a general CV/ML reader through the 5-beat funnel, about one sentence per beat (beats 2 and 3 may share one): "
        "(1) topic & motivation -> (2) dominant paradigm -> (3) failure mode & root cause -> (4) key insight -> (5) conceptual approach & empirical payoff.",
        "forbidden": "Opening with 'We propose/present ...' before the topic and the problem are grounded; architecture details, internal module names, "
        "loss decompositions, hyperparameters, step-by-step pipelines, undefined acronyms.",
    },
    "introduction": {
        "max_zoom": "L3",
        "isolate": True,
        "role": "Onboard a non-specialist reader along L1 -> L2 -> L3 through the 5-beat funnel: (1) topic & real-world motivation, "
        "(2) dominant paradigm, (3) failure mode & intuitive root cause, (4) key insight & why it fixes that cause, "
        "(5) conceptual approach, contributions (max 3), and headline payoff.",
        "forbidden": "Jumping from 'Task X is important' straight to 'We propose Y'; How (implementation steps), display equations/formulas, "
        "loss breakdowns, module internals, hyperparameters, pipeline walkthroughs.",
    },
    "related work": {
        "max_zoom": "L3",
        "isolate": True,
        "role": "Draw taxonomy axes and structural boundaries between prior paradigms and this work.",
        "forbidden": "Explaining how our method works (limit mentions of our method to 1-2 contrastive sentences at subsection end); sequential paper listing (A did X. B did Y.) without comparison axes.",
    },
    "method": {
        "max_zoom": "L4",
        "isolate": False,
        "role": "Sole home for formalization, procedure, and design assumptions. Give the intuition before the math, and reserve numbered "
        "display equations for the 1-3 core novel mechanisms, each paired with its plain-language intuition and a figure pointer.",
        "forbidden": "Numbered display equations for standard off-the-shelf operations (LayerNorm, MLP, Softmax, ReLU/GELU, linear projections, "
        "standard cross-entropy/MSE): keep them in prose or inline notation; repeating long motivational background from Introduction; "
        "stating untested design intent as an established mechanism.",
    },
    "experiments": {
        "max_zoom": "L4",
        "isolate": False,
        "role": RESULTS_ROLE,
        "forbidden": RESULTS_FORBIDDEN,
    },
    "results": {
        "max_zoom": "L4",
        "isolate": False,
        "role": RESULTS_ROLE,
        "forbidden": RESULTS_FORBIDDEN,
    },
    "ablation": {
        "max_zoom": "L4",
        "isolate": False,
        "role": RESULTS_ROLE,
        "forbidden": RESULTS_FORBIDDEN,
    },
    "discussion": {
        "max_zoom": "L3",
        "isolate": False,
        "role": "Synthesize implications, bounds of interpretation, limitations, and field relevance.",
        "forbidden": "Verbatim Abstract repetition; new unverified claims; ending with a weak Future Work shopping list.",
    },
    "conclusion": {
        "max_zoom": "L3",
        "isolate": False,
        "role": "Synthesize implications, bounds of interpretation, limitations, and field relevance.",
        "forbidden": "Verbatim Abstract repetition; new unverified claims; ending with a weak Future Work shopping list.",
    },
}


def normalize_section_key(name: str) -> str:
    cleaned = re.sub(r"^\d+(?:\.\d+)*\.?\s*", "", name.strip().lower())
    cleaned = re.sub(r"\s+", " ", cleaned)
    if cleaned in ("intro",):
        return "introduction"
    if cleaned in ("related works", "prior work", "literature review"):
        return "related work"
    if cleaned in ("methods", "methodology", "approach", "proposed method"):
        return "method"
    if cleaned in ("experiment", "experimental results", "evaluation"):
        return "experiments"
    if cleaned in ("conclusions", "discussion and conclusion", "conclusion and discussion"):
        return "conclusion"
    return cleaned


# Matched as substrings, so "Ablation Study", "Results and Discussion", "Our Approach" and "Method Overview" resolve too.
RESULT_SECTION_WORDS = ("result", "experiment", "ablation", "evaluation")
METHOD_SECTION_WORDS = ("method", "approach", "framework")
_SETUP_TERM = (
    r"(?:experimental\s+)?(?:setups?|settings?|implementation(?:\s+details)?|training(?:\s+details)?|datasets?|"
    r"benchmarks?|metrics?|evaluation\s+(?:protocols?|metrics?|setups?|settings?)|baselines?|hyper-?parameters?)"
)
# "Experimental Setup", "Datasets and Evaluation Metrics", "Implementation Details", "Datasets \& Metrics".
_SETUP_TERMS = rf"{_SETUP_TERM}(?:\s*(?:,|\\?&|\band\b)\s*{_SETUP_TERM})*"
SETUP_TITLE_RE = re.compile(rf"\s*{_SETUP_TERMS}\s*\.?\s*", re.I)


def section_contract_key(name: str) -> str | None:
    """The SECTION_CONTRACTS key a section name resolves to, or None for setup-like and unknown sections.
    `pack-context` and `leakage` both use it, so a section gets the same rules in its brief and its checks."""
    key = normalize_section_key(name)
    if key in SECTION_CONTRACTS:
        return key
    if SETUP_TITLE_RE.fullmatch(key):
        return None
    for k in SECTION_CONTRACTS:
        if k in key:
            return k
    if any(word in key for word in RESULT_SECTION_WORDS):
        return "results"
    if any(word in key for word in METHOD_SECTION_WORDS):
        return "method"
    return None


def section_contract_for(name: str) -> dict[str, object]:
    key = section_contract_key(name)
    if key is not None:
        return SECTION_CONTRACTS[key]
    return {
        "max_zoom": "L4",
        "isolate": False,
        "role": "Fulfill the locked outline rows for this section.",
        "forbidden": "Inventing numbers, citations, or claims beyond claims.md.",
    }


def outline_skeleton_issues(outline_text: str, target_section: str | None = None) -> list[Item]:
    """Static checks for Logic Skeleton fields in outline.md."""
    items: list[Item] = []
    sec_entries = md_sections_with_lines(outline_text)

    for heading, body_part, start_line in sec_entries:
        if heading.lower() != "sections":
            continue
        for row, rel_line in table_rows(body_part):
            line_no = start_line + rel_line - 1
            sec_name = row.get("section", "").strip()
            if not sec_name:
                continue
            if target_section is not None and not same_name(sec_name, target_section):
                continue
            if "max zoom" in row:
                mz = row.get("max zoom", "").strip()
                if is_empty_cell(mz):
                    items.append(
                        Item(
                            "lint-state",
                            "error",
                            f"outline.md:{line_no}",
                            f"Section `{sec_name}` has empty `Max zoom`: set L1, L2, L3, or L4",
                        )
                    )
                else:
                    mz_norm = mz.split()[0].lower()
                    if mz_norm not in VALID_ZOOM_LEVELS:
                        items.append(
                            Item(
                                "lint-state",
                                "error",
                                f"outline.md:{line_no}",
                                f"Section `{sec_name}` has invalid `Max zoom` `{mz}`: must be L1, L2, L3, or L4",
                            )
                        )
                    elif normalize_section_key(sec_name) in NO_L4_SECTIONS and mz_norm == "l4":
                        items.append(
                            Item(
                                "lint-state",
                                "error",
                                f"outline.md:{line_no}",
                                f"Section `{sec_name}` sets `Max zoom` to L4: Abstract, Introduction, and Related Work must not exceed L3",
                            )
                        )

    all_para_ids: set[str] = set()
    seen_para_ids: dict[str, tuple[str, int]] = {}
    para_sections: list[tuple[str, list[tuple[dict[str, str], int]]]] = []
    for heading, body_part, start_line in sec_entries:
        if not heading.lower().startswith("paragraphs:"):
            continue
        sec_label = heading.split(":", 1)[1].strip()
        rows = [(row, start_line + rel_line - 1) for row, rel_line in table_rows(body_part)]
        for row, line_no in rows:
            pid = row.get("id", "").strip()
            if pid and not is_empty_cell(pid):
                if pid in seen_para_ids:
                    prev_sec, prev_line = seen_para_ids[pid]
                    if target_section is None or same_name(sec_label, target_section) or same_name(prev_sec, target_section):
                        items.append(
                            Item(
                                "lint-state",
                                "error",
                                f"outline.md:{line_no}",
                                f"Duplicate paragraph ID `{pid}` in `{sec_label}` (already defined in `{prev_sec}` at outline.md:{prev_line})",
                            )
                        )
                else:
                    seen_para_ids[pid] = (sec_label, line_no)
                all_para_ids.add(pid)
        para_sections.append((sec_label, rows))

    next_edges: dict[str, tuple[str, str, int]] = {}
    for sec_label, rows in para_sections:
        in_scope = target_section is None or same_name(sec_label, target_section)
        if not rows:
            continue
        if in_scope and normalize_section_key(sec_label) == "introduction" and len(rows) < 4:
            first_line = rows[0][1]
            items.append(
                Item(
                    "lint-state",
                    "warning",
                    f"outline.md:{first_line}",
                    f"[SKELETON-INTRO-JUMP] `## Paragraphs: {sec_label}` has only {len(rows)} paragraph(s): walk a non-specialist through the 5-beat funnel (Topic & motivation -> Dominant paradigm -> Failure mode & root cause -> Key insight -> Approach & payoff)",
                )
            )
        headers = set(rows[0][0].keys())
        has_topic = "topic sentence" in headers
        has_bridge = "bridge" in headers
        if in_scope and (not has_topic or not has_bridge):
            missing_cols = [c for c, ok in (("Topic sentence", has_topic), ("Bridge", has_bridge)) if not ok]
            items.append(
                Item(
                    "lint-state",
                    "warning",
                    f"outline.md ({sec_label})",
                    f"`## Paragraphs: {sec_label}` uses legacy schema (missing {', '.join(missing_cols)}): upgrade to Logic Skeleton columns",
                )
            )
        for idx, (row, line_no) in enumerate(rows):
            raw_pid = row.get("id", "").strip()
            pid = raw_pid or f"row-{idx + 1}"
            loc = f"outline.md:{line_no}"
            nxt = row.get("next", "").strip()
            has_next = not is_empty_cell(nxt) and nxt.lower() not in ("end", "last")
            if raw_pid and not is_empty_cell(raw_pid) and has_next and nxt in all_para_ids and raw_pid not in next_edges:
                next_edges[raw_pid] = (nxt, sec_label, line_no)
            if not in_scope:
                continue
            if has_topic and is_empty_cell(row.get("topic sentence", "")):
                items.append(
                    Item(
                        "lint-state",
                        "error",
                        loc,
                        f"Paragraph `{pid}` in `{sec_label}` has empty `Topic sentence`: lock 1-sentence claim before drafting",
                    )
                )
            is_last = idx == len(rows) - 1
            if has_bridge and (has_next or not is_last) and is_empty_cell(row.get("bridge", "")):
                items.append(
                    Item(
                        "lint-state",
                        "error",
                        loc,
                        f"Paragraph `{pid}` in `{sec_label}` has empty `Bridge`: state why the next paragraph follows logically",
                    )
                )
            if has_next and nxt not in all_para_ids:
                items.append(
                    Item(
                        "lint-state",
                        "error",
                        loc,
                        f"Paragraph `{pid}` in `{sec_label}` points `Next` to `{nxt}`, which is not defined in outline.md",
                    )
                )

    # Detect cycles in paragraph `Next` links (including self-loops)
    visited_global: set[str] = set()
    reported_cycles: set[frozenset[str]] = set()
    for start_pid in next_edges:
        if start_pid in visited_global:
            continue
        path: list[str] = []
        pos: dict[str, int] = {}
        cur: str | None = start_pid
        while cur is not None and cur in next_edges:
            if cur in pos:
                cycle = path[pos[cur] :] + [cur]
                cycle_key = frozenset(cycle[:-1])
                if cycle_key not in reported_cycles:
                    reported_cycles.add(cycle_key)
                    closing_pid = cycle[-2]
                    _, c_sec, c_line = next_edges[closing_pid]
                    if target_section is None or any(
                        same_name(next_edges[n][1], target_section) for n in cycle[:-1] if n in next_edges
                    ):
                        items.append(
                            Item(
                                "lint-state",
                                "error",
                                f"outline.md:{c_line}",
                                f"Paragraph `Next` cycle detected in `{c_sec}`: {' -> '.join(cycle)}",
                            )
                        )
                break
            if cur in visited_global:
                break
            pos[cur] = len(path)
            path.append(cur)
            cur = next_edges[cur][0]
        visited_global.update(path)
    return items

EVIDENCE_ID_RE = re.compile(r"\bE\d+\b")


PROTECTED_STATE_FILES = {
    "project.md",
    "evidence.md",
    "claims.md",
    "design.md",
    "interrogation.md",
    "story-lock.md",
    "outline.md",
    "decisions.tsv",
}


def validate_pack_out_path(out_path: Path, state_dir: Path) -> str | None:
    """Reject symlinks, directories, and protected .paper-stack/ state files as pack-context --out targets."""
    if out_path.is_symlink():
        return f"Refusing to write to symlink: {out_path}"
    if out_path.exists() and out_path.is_dir():
        return f"Refusing to overwrite directory: {out_path}"
    try:
        out_resolved = out_path.resolve()
        state_resolved = state_dir.resolve()
    except OSError as exc:
        return f"Invalid output path {out_path}: {exc}"
    if out_resolved.parent == state_resolved and out_resolved.name.lower() in PROTECTED_STATE_FILES:
        return f"Refusing to overwrite protected state file: {out_path}"
    return None


def pack_context(directory: Path, section: str, allow_unconfirmed: bool = False) -> tuple[str | None, str | None]:
    """Build an isolated context packet for a single section from .paper-stack/."""
    outline_path = directory / "outline.md"
    if not outline_path.is_file():
        return None, f"{outline_path} does not exist: run outline first"

    if not allow_unconfirmed:
        gate_ok, gate_reasons = run_gate(directory, lock_only=False, section=section)
        if not gate_ok:
            details = "\n".join(f"- {r}" for r in gate_reasons)
            return None, (
                f"Gate failed for `{section}` — refusing to build context packet "
                f"(pass --allow-unconfirmed to override):\n{details}"
            )

    _, obody = split_header(read_text(outline_path))
    sec_entries = md_sections_with_lines(obody)
    secs = {h.lower(): b.strip() for h, b, _ in sec_entries}

    matched_heading: str | None = None
    matched_body: str = ""
    available: list[str] = []
    for heading, body_part, _ in sec_entries:
        if heading.lower().startswith("paragraphs:"):
            sec_label = heading.split(":", 1)[1].strip()
            available.append(sec_label)
            if matched_heading is None and same_name(sec_label, section):
                matched_heading = sec_label
                matched_body = body_part.strip()
    if matched_heading is None:
        return None, f"outline.md has no `## Paragraphs: {section}` table (available: {', '.join(available) or 'none'})"

    contract = section_contract_for(matched_heading)
    max_zoom = str(contract["max_zoom"])
    negative_constraints = str(contract["forbidden"])
    isolate = bool(contract["isolate"])

    sec_meta_row: dict[str, str] | None = None
    if "sections" in secs:
        for row, _ in table_rows(secs["sections"]):
            if same_name(row.get("section", ""), matched_heading):
                sec_meta_row = row
                if row.get("max zoom", "").strip() and not is_empty_cell(row.get("max zoom", "")):
                    max_zoom = row["max zoom"].strip()
                if row.get("negative constraints", "").strip() and not is_empty_cell(row.get("negative constraints", "")):
                    negative_constraints = row["negative constraints"].strip()
                break

    para_rows = table_rows(matched_body)
    cited_claims = sorted(set(CLAIM_ID_RE.findall(matched_body)), key=lambda c: int(c[1:]))
    cited_evidence: set[str] = set(EVIDENCE_ID_RE.findall(matched_body))

    claims_by_id, _ = parse_claims(directory / "claims.md")
    selected_claims: list[dict[str, str]] = []
    for cid in cited_claims:
        row = claims_by_id.get(cid)
        if row:
            selected_claims.append(row)
            cited_evidence.update(EVIDENCE_ID_RE.findall(row.get("evidence", "")))

    selected_evidence: list[dict[str, str]] = []
    ev_path = directory / "evidence.md"
    if ev_path.is_file() and cited_evidence:
        for row, _ in table_rows(read_text(ev_path)):
            eid = row.get("id", "").strip()
            if eid in cited_evidence:
                selected_evidence.append(row)

    lock_central = ""
    lock_reader = ""
    lock_contribs = ""
    lock_terms = ""
    lock_path = directory / "story-lock.md"
    if lock_path.is_file():
        _, lbody = split_header(read_text(lock_path))
        lsecs = md_sections(lbody)
        lock_central = lsecs.get("central claim", "").strip()
        lock_reader = lsecs.get("reader", "").strip()
        lock_terms = lsecs.get("terms", "").strip()
        if normalize_section_key(matched_heading) in ("abstract", "introduction", "discussion", "conclusion"):
            lock_contribs = lsecs.get("contributions", "").strip()

    out: list[str] = [
        f"# Isolated Context Packet: {matched_heading}",
        "",
        "## Isolation & Writing Constraints",
        f"- **Section role:** {contract['role']}",
        f"- **Max zoom:** `{max_zoom}` (dropping below `{max_zoom}` into `L4` implementation details is a failure)"
        if max_zoom.upper() != "L4"
        else f"- **Max zoom:** `{max_zoom}`",
        f"- **Negative constraints (FORBIDDEN):** {negative_constraints}",
        "- **Immutable Logic Skeleton:** Do not reorder, merge, drop paragraphs, alter Topic sentence claims, or reverse Bridges.",
        "- **Paragraph-boundary Given-New:** Paragraph k (k >= 2) sentence 1 MUST organically pick up paragraph k-1's `Ends with` concept.",
    ]
    if isolate:
        out.append(
            "- **Context barrier (HARD):** Do NOT open `sections/method.*`, method notes, raw training logs, or other `.paper-stack/` files."
        )

    if sec_meta_row:
        out += [
            "",
            "## Section Metadata",
            f"- Context: {sec_meta_row.get('context', '-')}",
            f"- Content: {sec_meta_row.get('content', '-')}",
            f"- Conclusion: {sec_meta_row.get('conclusion', '-')}",
            f"- Budget: {sec_meta_row.get('budget', '-')}",
        ]

    if lock_central or lock_reader or lock_contribs:
        out += ["", "## Story Lock Anchor"]
        if lock_central:
            out.append(f"- **Central claim:** {lock_central}")
        if lock_reader:
            out.append(f"- **Reader:** {lock_reader}")
        if lock_contribs:
            out += ["", "### Contributions", lock_contribs]

    if lock_terms:
        out += ["", "## Terms (use strictly)", lock_terms]

    out += ["", "## Locked Logic Skeleton", "```text"]
    for row, _ in para_rows:
        pid = row.get("id", "-")
        topic = row.get("topic sentence", "") or row.get("reader should understand", "-")
        bridge = row.get("bridge", "")
        nxt = row.get("next", "-")
        out.append(f"[{pid}] Claim: {topic}")
        if bridge and not is_empty_cell(bridge):
            out.append(f"  └─ Bridge -> {nxt}: {bridge}")
    out.append("```")

    out += ["", f"## Paragraphs: {matched_heading}", matched_body]

    out += ["", "## Cited Claims (exact allowed wording)"]
    if selected_claims:
        out += [
            "| ID | Status | Scope | Allowed wording | Evidence |",
            "|---|---|---|---|---|",
        ]
        for r in selected_claims:
            allowed = r.get("allowed wording", "").strip()
            if r.get("status", "").strip().lower() == "supported" and (is_empty_cell(allowed) or allowed.lower() == "as claimed"):
                allowed = r.get("claim (as the authors want it)", "")
            out.append(
                f"| {md_cell(r.get('id', ''))} | {md_cell(r.get('status', ''))} | {md_cell(r.get('scope', ''))} | "
                f"{md_cell(allowed)} | {md_cell(r.get('evidence', ''))} |"
            )
    else:
        out.append("No claims cited in this section's paragraph table.")

    out += ["", "## Cited Evidence Summary"]
    if selected_evidence:
        out += [
            "| ID | What it shows | Key numbers | Conditions | Caveats | Source |",
            "|---|---|---|---|---|---|",
        ]
        for r in selected_evidence:
            src_cell = "[isolated — use Key numbers only]" if isolate else r.get("source", "")
            out.append(
                f"| {md_cell(r.get('id', ''))} | {md_cell(r.get('what it shows', ''))} | {md_cell(r.get('key numbers', ''))} | "
                f"{md_cell(r.get('conditions', ''))} | {md_cell(r.get('caveats', ''))} | {md_cell(src_cell)} |"
            )
    else:
        out.append("No evidence rows referenced by this section.")

    return "\n".join(out) + "\n", None


DISPLAY_MATH_RE = re.compile(
    r"\\begin\{(?:equation|align|eqnarray|gather|multline)\*?\}|\\\[.*?\\\]|\$\$.*?\$\$",
    re.S,
)
LOSS_NOTATION_RE = re.compile(
    r"\\mathcal\{L\}|\\ell_|\\arg\s*\\?(?:min|max)|\\nabla\b|"
    r"\b(?:loss function|objective function|cross[- ]entropy loss|MSE loss|KL divergence|L1 loss|L2 loss)\b",
    re.I,
)
IMPL_LEAK_RE = re.compile(
    r"\b(?:learning rate|batch size|AdamW|Adam optimizer|SGD|weight decay|cosine annealing|warmup|PyTorch|TensorFlow|"
    r"CUDA|NVIDIA|RTX\s*\d+|A100|V100|H100|GPU hours?|\d+\s+epochs?)\b",
    re.I,
)
CONTRACTION_RE = re.compile(
    r"\b(?:don't|doesn't|didn't|can't|couldn't|won't|wouldn't|shouldn't|isn't|aren't|wasn't|weren't|"
    r"haven't|hasn't|hadn't|it's|that's|there's|we're|they're|you're)\b",
    re.I,
)
CITE_SUBJECT_INLINE_RE = re.compile(
    r"(?:^|[.!?]\s+|\n\s*)(?:\\cite[a-z]*\*?(?:\[[^\]]*\])*\{[^}]+\}|\[\d+(?:\s*,\s*\d+)*\])\s+"
    r"(?:show|shows|showed|propose|proposes|proposed|introduce|introduces|introduced|demonstrate|demonstrates|use|uses|used|present|presents|presented)\b",
    re.I,
)
RW_AUTHOR_ENUM_RE = re.compile(
    r"(?:\b[A-Z][a-z]+\s+et\s+al\.|\\cite[a-z]*\*?\{[^}]+\})\s*"
    r"(?:\\cite[a-z]*\*?\{[^}]+\}\s*)?"
    r"\b(?:propose|proposes|proposed|introduce|introduces|introduced|present|presents|presented|"
    r"use|uses|used|employ|employs|employed|adopt|adopts|adopted|develop|develops|developed|extend|extends|extended)\b",
    re.I,
)
RW_CONTRAST_RE = re.compile(
    r"\b(?:however|unlike|in contrast|whereas|while|differ|differs|different|limitation|limitations|"
    r"fail|fails|struggle|struggles|ours|our method|our approach|our framework|instead|by contrast|on the other hand)\b",
    re.I,
)
WEAK_FUTURE_RE = re.compile(
    r"\b(?:in the future,?\s+we\s+(?:plan|intend|hope|aim)\s+to|we leave\b.{0,40}\b(?:for|to) future work|as future work)\b",
    re.I,
)

DISPLAY_MATH_BLOCK_RE = re.compile(
    r"\\begin\{(equation|align|eqnarray|gather|multline)\*?\}(.*?)\\end\{\1\*?\}|\\\[(.*?)\\\]|\$\$(.*?)\$\$",
    re.S,
)
BOILERPLATE_OP_RE = re.compile(
    r"\b(?:LayerNorm|BatchNorm|GroupNorm|RMSNorm|LN|BN|Softmax|softmax|ReLU|GELU|SiLU|Sigmoid|MLP|FFN|"
    r"Linear|FC|Concat|Dropout|AvgPool|MaxPool|Conv\d*D?|CE|CrossEntropy|MSE)\b",
)
# (?![A-Za-z]) rather than \b: `\sum_{i}` and `\max_k` are followed by `_`, which \b treats as a word character.
NOVEL_MATH_CUE_RE = re.compile(
    r"\\(?:sum|prod|int|arg\s*min|arg\s*max|min|max|inf|sup|mathbb|mathcal|partial|nabla|forall|exists|propto|odot|otimes)(?![A-Za-z])",
)
# Prose values with more decimals than the 1 the principle allows: percentages and points at any scale, and
# 0-100 scores followed by a metric name. 0.93 AUC and 32.45 dB keep their usual two decimals.
PROSE_OVERPREC_RE = re.compile(
    r"(?<![\w.])(?:\d+\.(?P<pct>\d{2,})\s*(?:\\?%|percent\b|pp\b|points?\b)"
    r"|\d{2,3}\.(?P<score>\d{2,})\s*(?:mAP|AP(?:50|75|[SML])?|mIoU|IoU|AUC|F1|acc(?:uracy)?|top-?[15])\b)",
    re.I,
)
# Interpretation, not comparison: "outperforms", "improves" or "while" restate a result without saying what it means.
TAKEAWAY_CUE_RE = re.compile(
    r"\b(?:suggest\w*|confirm\w*|indicat\w*|reveal\w*|impl(?:y|ies|ied)|means?\s+that|because|due\s+to|"
    r"attribut\w*|explain\w*|consistent\s+with|therefore|thus|hence|trade[- ]?off|bottleneck|essential|"
    r"critical|crucial|insufficient|redundant|negligible|complementary|saturat\w*)\b",
    re.I,
)
ABST_PROPOSE_FIRST_RE = re.compile(
    r"^\s*(?:in this (?:paper|work|study),?\s+)?we\s+(?:propose|present|introduce|develop|design|build)\b",
    re.I,
)


def line_at(text: str, pos: int) -> int:
    return text.count("\n", 0, pos) + 1


def reported_numbers(prose: str, start: int, end: int) -> int:
    """How many reported values prose[start:end] holds. Like `numbers`, this skips digits that are
    part of a name (ResNet-50, ViT-B/16) and labels such as "Table 2"."""
    return sum(
        1
        for m in NUM_RE.finditer(prose, start, end)
        if not LABEL_CONTEXT_RE.search(prose[max(0, m.start("num") - 16) : m.start("num")])
    )


FLOAT_ENV_RE = re.compile(r"\\begin\{(table|figure)(\*?)\}.*?\\end\{\1\2\}", re.S)
# A run-in heading such as `\paragraph{Setup.}`, `\textbf{Implementation details:}` or `Datasets.`; a sentence
# that merely starts with "Training ..." is still results prose.
SETUP_PARA_RE = re.compile(rf"^\s*(?:\\(?:paragraph\*?|textbf|textit|emph)\{{\s*)?{_SETUP_TERMS}\s*[.:}}]", re.I)
HEADING_CMD_RE = re.compile(r"\\(?P<sub>(?:sub)*)section\*?(?![A-Za-z])")


def setup_spans(raw: str) -> list[tuple[int, int]]:
    """Text under a setup-like heading (`\\subsection{Experimental Setup}`, `\\subsubsection{Implementation
    Details}`), from the heading to the next heading of the same or a higher level."""
    heads = []
    for m in HEADING_CMD_RE.finditer(raw):
        arg = braced_arg(raw, m.end())
        if arg is not None:
            title = re.sub(r"\\label\{[^{}]*\}", " ", arg[1])
            heads.append((m.start(), arg[0], len(m.group("sub")) // 3, title))
    spans = []
    for k, (_, head_end, level, title) in enumerate(heads):
        if SETUP_TITLE_RE.fullmatch(title):
            stop = next((start for start, _, lvl, _ in heads[k + 1 :] if lvl <= level), len(raw))
            spans.append((head_end, stop))
    return spans
TABULAR_BEGIN_RE = re.compile(r"\\begin\{(tabular\*?|tabularx|tabulary|longtable)\}")


def tabular_blocks(text: str) -> list[tuple[int, int, str, str]]:
    """(start, end, column spec, body) of each tabular-like environment. Arguments are read as
    balanced groups, so `[t]{l|c}`, `{@{}l|cc@{}}` and `{lp{2cm}|c}` keep their full column spec."""
    blocks = []
    for m in TABULAR_BEGIN_RE.finditer(text):
        env = m.group(1)
        i, args = m.end(), []
        while len(args) < ENV_ARGS[env]:
            j = skip_space(text, i)
            if j >= len(text) or text[j] not in "[{":
                break
            end = group_end(text, j)
            if end == -1:
                break
            if text[j] == "{":
                args.append(text[j + 1 : end - 1])
            i = end
        close = text.find(f"\\end{{{env}}}", i)
        if len(args) < ENV_ARGS[env] or close == -1:
            continue
        blocks.append((m.start(), close + len(env) + 6, args[-1], text[i:close]))
    return blocks


def check_leakage(docs: list[Doc], section: str) -> list[Item]:
    """Static detector for L4 Method leakage, Related Work listing, and academic formality rules."""
    items: list[Item] = []
    sec_key = normalize_section_key(section)
    is_no_l4 = sec_key in NO_L4_SECTIONS
    is_rw = sec_key == "related work"
    is_concl = sec_key in ("conclusion", "discussion")
    contract_key = section_contract_key(section)
    is_method = contract_key == "method"
    is_result = contract_key in ("experiments", "results", "ablation")

    for doc in docs:
        # Captions and cells are not results prose: `tables` checks them.
        table_spans = (
            [(s, e) for s, e, _, _ in tabular_blocks(doc.raw)] + [m.span() for m in FLOAT_ENV_RE.finditer(doc.raw)]
            if is_result
            else []
        )
        setup_ranges = setup_spans(doc.raw) if is_result else []
        if sec_key == "abstract":
            ab_sents = split_sentences(doc.prose, 0, len(doc.prose))
            if ab_sents:
                first_ab = doc.prose[ab_sents[0][0] : ab_sents[0][1]].strip()
                if ABST_PROPOSE_FIRST_RE.search(first_ab):
                    ln = line_at(doc.raw, ab_sents[0][0])
                    items.append(
                        Item(
                            "leakage",
                            "warning",
                            f"{doc.name}:{ln}",
                            "[ABST-NO-GROUNDING] Abstract opens directly with `We propose/present...`: ground the topic, real-world motivation, and root-cause gap first so non-specialists can follow",
                            excerpt(doc.raw, ab_sents[0][0], min(ab_sents[0][1], ab_sents[0][0] + 90)),
                        )
                    )
                if len(ab_sents) < 4:
                    ln = line_at(doc.raw, ab_sents[0][0])
                    items.append(
                        Item(
                            "leakage",
                            "info",
                            f"{doc.name}:{ln}",
                            f"[ABST-TOO-ABRUPT] Abstract has only {len(ab_sents)} sentence(s): walk through the 5-beat funnel (Topic & motivation -> Dominant paradigm -> Failure mode & root cause -> Key insight -> Approach & payoff)",
                        )
                    )

        if is_no_l4:
            for m in DISPLAY_MATH_RE.finditer(doc.raw):
                ln = line_at(doc.raw, m.start())
                lvl = "error" if sec_key in ("abstract", "introduction") else "warning"
                items.append(
                    Item(
                        "leakage",
                        lvl,
                        f"{doc.name}:{ln}",
                        f"[L4-MATH] Display equation in {section}: move equations to Method (Max zoom: L3)",
                        excerpt(doc.raw, m.start(), m.end()),
                    )
                )
            for m in LOSS_NOTATION_RE.finditer(doc.raw):
                ln = line_at(doc.raw, m.start())
                items.append(
                    Item(
                        "leakage",
                        "warning",
                        f"{doc.name}:{ln}",
                        f"[L4-LOSS] Loss/optimization detail `{m.group(0)}` in {section}: keep L4 formalism in Method",
                        excerpt(doc.raw, m.start(), m.end()),
                    )
                )
            for m in IMPL_LEAK_RE.finditer(doc.prose):
                ln = line_at(doc.raw, m.start())
                items.append(
                    Item(
                        "leakage",
                        "warning",
                        f"{doc.name}:{ln}",
                        f"[L4-IMPL] Implementation/hyperparameter detail `{m.group(0)}` in {section}: move to Method or Experiments",
                        excerpt(doc.raw, m.start(), m.end()),
                    )
                )

        for m in CONTRACTION_RE.finditer(doc.prose):
            ln = line_at(doc.raw, m.start())
            items.append(
                Item(
                    "leakage",
                    "warning",
                    f"{doc.name}:{ln}",
                    f"[FORMAL-CONTRACTION] Avoid contraction `{m.group(0)}` in academic prose",
                    excerpt(doc.raw, m.start(), m.end()),
                )
            )
        for m in re.finditer(r"!", doc.prose):
            ln = line_at(doc.raw, m.start())
            items.append(
                Item(
                    "leakage",
                    "warning",
                    f"{doc.name}:{ln}",
                    "[FORMAL-EXCLAMATION] Avoid exclamation marks in academic prose",
                    excerpt(doc.raw, m.start(), m.end()),
                )
            )

        for p_start, p_end in paragraphs(doc):
            raw_para = doc.raw[p_start:p_end]
            for m_cs in CITE_SUBJECT_INLINE_RE.finditer(raw_para):
                pos = p_start + m_cs.start()
                ln = line_at(doc.raw, pos)
                items.append(
                    Item(
                        "leakage",
                        "warning",
                        f"{doc.name}:{ln}",
                        "[FORMAL-CITE-SUBJECT] Do not use a citation as the grammatical subject (`Author et al. \\cite{...} show`)",
                        excerpt(doc.raw, pos, min(p_end, pos + 70)),
                    )
                )

            if is_rw:
                enum_hits = len(RW_AUTHOR_ENUM_RE.findall(raw_para))
                has_contrast = bool(RW_CONTRAST_RE.search(doc.prose[p_start:p_end]))
                if enum_hits >= 3 and not has_contrast:
                    ln = line_at(doc.raw, p_start)
                    items.append(
                        Item(
                            "leakage",
                            "warning",
                            f"{doc.name}:{ln}",
                            f"[RW-LISTING] Related Work paragraph lists {enum_hits} works sequentially without contrastive synthesis or boundary against our approach",
                            excerpt(doc.raw, p_start, min(p_end, p_start + 80)),
                        )
                    )

            if is_concl:
                m_fw = WEAK_FUTURE_RE.search(doc.prose[p_start:p_end])
                if m_fw:
                    ln = line_at(doc.raw, p_start + m_fw.start())
                    items.append(
                        Item(
                            "leakage",
                            "warning",
                            f"{doc.name}:{ln}",
                            "[WEAK-FUTURE] Avoid ending with a weak Future Work shopping list; close with conclusions and broader implications",
                            excerpt(doc.raw, p_start + m_fw.start(), p_start + m_fw.end()),
                        )
                    )

            if is_result and not any(s <= p_start < e for s, e in table_spans):
                prose_para = doc.prose[p_start:p_end]
                # Setup, dataset and implementation paragraphs list settings, not results to interpret:
                # a run-in `\paragraph{Setup.}`, or any paragraph under `\subsection{Experimental Setup}`.
                is_setup = bool(SETUP_PARA_RE.match(raw_para)) or any(s <= p_end - 1 < e for s, e in setup_ranges)
                for s_start, s_end in split_sentences(doc.prose, p_start, p_end):
                    n_nums = reported_numbers(doc.prose, s_start, s_end)
                    if n_nums >= 5 and not is_setup:
                        ln = line_at(doc.raw, s_start)
                        items.append(
                            Item(
                                "leakage",
                                "warning",
                                f"{doc.name}:{ln}",
                                f"[RESULT-NUM-DUMP] Sentence recites {n_nums} numbers in prose: keep exact values in the table and highlight key deltas/trends instead",
                                excerpt(doc.raw, s_start, min(s_end, s_start + 90)),
                            )
                        )
                for m_op in PROSE_OVERPREC_RE.finditer(raw_para):
                    pos = p_start + m_op.start()
                    ln = line_at(doc.raw, pos)
                    places = len(m_op.group("pct") or m_op.group("score"))
                    items.append(
                        Item(
                            "leakage",
                            "warning",
                            f"{doc.name}:{ln}",
                            f"[RESULT-OVERPRECISION] `{m_op.group(0).strip()}` uses {places} decimal places in prose: give 1 decimal in narrative prose and keep exact precision in tables",
                            excerpt(doc.raw, pos, p_start + m_op.end()),
                        )
                    )
                if not is_setup and reported_numbers(doc.prose, p_start, p_end) >= 4 and not TAKEAWAY_CUE_RE.search(prose_para):
                    ln = line_at(doc.raw, p_start)
                    items.append(
                        Item(
                            "leakage",
                            "info",
                            f"{doc.name}:{ln}",
                            "[RESULT-NO-TAKEAWAY] Numeric Results/Ablation paragraph reports scores without an interpretation ('So what?'): say what the result confirms, narrows, or refutes",
                            excerpt(doc.raw, p_start, min(p_end, p_start + 90)),
                        )
                    )

        if is_method:
            eq_blocks = list(DISPLAY_MATH_BLOCK_RE.finditer(doc.raw))
            for m_eq in eq_blocks:
                body = next((g for g in m_eq.groups()[1:] if g is not None), "")
                body_clean = re.sub(r"\\label\{[^}]*\}", "", body).strip()
                # Look for novel math only right of the first `=`: the defined symbol is usually `\mathcal{L}_{...}`,
                # which would otherwise excuse a plain `\mathcal{L}_{cls} = \mathrm{CE}(\hat{y}, y)`.
                rhs = body_clean.split("=", 1)[-1]
                if len(body_clean) <= 140 and BOILERPLATE_OP_RE.search(rhs) and not NOVEL_MATH_CUE_RE.search(rhs):
                    ln = line_at(doc.raw, m_eq.start())
                    items.append(
                        Item(
                            "leakage",
                            "warning",
                            f"{doc.name}:{ln}",
                            "[METHOD-BOILERPLATE-EQ] Display equation defines a standard off-the-shelf operation: demote boilerplate to concise prose and reserve numbered equations for core novel mechanisms",
                            excerpt(doc.raw, m_eq.start(), min(m_eq.end(), m_eq.start() + 90)),
                        )
                    )
            w_total = len(words(doc.prose))
            if len(eq_blocks) >= 6 and (len(eq_blocks) / max(1, w_total)) * 100.0 > 1.2:
                ratio = (len(eq_blocks) / max(1, w_total)) * 100.0
                items.append(
                    Item(
                        "leakage",
                        "warning",
                        f"{doc.name}:1",
                        f"[METHOD-EQ-DENSITY] Method has {len(eq_blocks)} display equations across {w_total} words ({ratio:.1f}/100w): reserve numbered equations for the 1–3 core novel mechanisms",
                    )
                )
    return items


FLOW_STOPWORDS = {
    "this", "that", "these", "those", "with", "from", "into", "over", "under", "about", "above", "below",
    "between", "through", "during", "before", "after", "their", "there", "where", "which", "while", "when",
    "what", "have", "has", "been", "being", "were", "will", "would", "could", "should", "also", "more",
    "most", "some", "such", "than", "then", "them", "they", "only", "both", "each", "other", "many",
    "much", "very", "well", "used", "using", "make", "makes", "made", "show", "shows", "shown", "work",
    "paper", "method", "approach", "model", "models", "however", "moreover", "furthermore", "additionally",
}
BACKREF_RE = re.compile(
    r"\b(?:this|these|that|those|such|its|their|the former|the latter|to address this|to overcome this|to mitigate this)\b",
    re.I,
)
EMPTY_OPENER_RE = re.compile(
    r"^\s*(?:moreover|furthermore|additionally|besides|in addition|next|second|third|also)\b[,\s]",
    re.I,
)


def content_stems(text: str) -> set[str]:
    out: set[str] = set()
    for w in words(text):
        wl = w.lower()
        if len(wl) >= 4 and wl not in FLOW_STOPWORDS and wl.isalpha():
            out.add(wl[:5])
    return out


def check_flow(docs: list[Doc]) -> list[Item]:
    """Static checks for inter-paragraph Given-New continuity, wall-of-text paragraphs, and em-dash overuse."""
    items: list[Item] = []
    for doc in docs:
        paras = paragraphs(doc)
        prev_last_sent: str | None = None
        for p_start, p_end in paras:
            prose_p = doc.prose[p_start:p_end]
            raw_p = doc.raw[p_start:p_end]
            w_list = words(prose_p)
            ln = line_at(doc.raw, p_start)
            if len(w_list) > 220:
                items.append(
                    Item(
                        "flow",
                        "warning",
                        f"{doc.name}:{ln}",
                        f"[FLOW-LONG-PARA] Paragraph has {len(w_list)} words (>220): consider splitting into one-message paragraphs",
                        excerpt(doc.raw, p_start, min(p_end, p_start + 60)),
                    )
                )
            dash_count = len(re.findall(r"—|---", raw_p))
            if dash_count >= 3:
                items.append(
                    Item(
                        "flow",
                        "warning",
                        f"{doc.name}:{ln}",
                        f"[FLOW-DASH] Paragraph uses {dash_count} em-dashes: replace with colons, commas, parentheses, or separate sentences",
                        excerpt(doc.raw, p_start, min(p_end, p_start + 60)),
                    )
                )
            sents = split_sentences(doc.prose, p_start, p_end)
            if len(sents) >= 2 and len(w_list) >= 20:
                first_sent = doc.prose[sents[0][0] : sents[0][1]]
                last_sent = doc.prose[sents[-1][0] : sents[-1][1]]
                if prev_last_sent is not None:
                    overlap = content_stems(prev_last_sent) & content_stems(first_sent)
                    has_backref = bool(BACKREF_RE.search(first_sent))
                    if not overlap and not has_backref:
                        if EMPTY_OPENER_RE.search(first_sent):
                            items.append(
                                Item(
                                    "flow",
                                    "warning",
                                    f"{doc.name}:{ln}",
                                    "[FLOW-BOUNDARY] Paragraph opens with a generic connective and shares no concept/back-reference with the previous paragraph's ending (Given-New break candidate)",
                                    excerpt(doc.raw, sents[0][0], min(sents[0][1], sents[0][0] + 80)),
                                )
                            )
                        else:
                            items.append(
                                Item(
                                    "flow",
                                    "info",
                                    f"{doc.name}:{ln}",
                                    "[FLOW-JUMP] Paragraph opening shares no content stem or back-reference with the previous paragraph's ending (possible abrupt topic jump)",
                                    excerpt(doc.raw, sents[0][0], min(sents[0][1], sents[0][0] + 80)),
                                )
                            )
                prev_last_sent = last_sent
            else:
                prev_last_sent = None
    return items


TABLE_ENV_RE = re.compile(r"\\begin\{table\*?\}(.*?)\\end\{table\*?\}", re.S)
CAPTION_CMD_RE = re.compile(r"\\caption\*?(?![A-Za-z])")
# `\\`, `\\*`, and either with a row-spacing argument such as `\\[2pt]`.
ROW_SEP_RE = re.compile(r"\\\\\*?(?:\s*\[[^\]]*\])?")
METRIC_HEADER_RE = re.compile(
    r"\b(?:Acc(?:uracy)?|mAP|AP|AUC|F1|PSNR|SSIM|FID|IoU|mIoU|Error|Err|FLOPs|GFLOPs|Params|FPS|Latency|MAE|RMSE|Top-1|Top-5)\b",
    re.I,
)
ARROW_CUE_RE = re.compile(r"\\(?:uparrow|downarrow|Uparrow|Downarrow)\b|[↑↓▲▼]")
HIGHLIGHT_CUE_RE = re.compile(r"\\(?:textbf|bf|mathbf)\b|\*\*[^*]+\*\*")
CHECKMARK_CUE_RE = re.compile(r"\\(?:checkmark|cmark|ding\{51\}|ding\{52\})|[✓✔]")
VERBOSE_ABL_ROW_RE = re.compile(r"^(?:w/o\b|without\b|ours\s*[+\-]|ours\s+w/|base(?:line)?\s*[+\-])", re.I)
CELL_DEC_NUM_RE = re.compile(r"^[+\-]?(\d+)\.(\d+)$")


CELL_WRAP_RE = re.compile(r"\\(?:textbf|underline|textit|emph|text|mathrm|mathbf|textcolor\{[^{}]*\})\{([^{}]*)\}")


def _strip_tex_cell(cell: str) -> str:
    # Unwrap from the innermost group outward, so `\textbf{89.123 \textcolor{teal}{(+4.5)}}` reaches `89.123`.
    txt, n = CELL_WRAP_RE.subn(r"\1", cell)
    while n:
        txt, n = CELL_WRAP_RE.subn(r"\1", txt)
    txt = re.sub(r"\\(?:scriptsize|footnotesize|small|tiny|color\{[^}]*\})\b", "", txt)
    txt = txt.replace("$", "").replace(r"\%", "").replace("%", "").strip()
    txt = re.split(r"\\pm|±|\(", txt, maxsplit=1)[0].strip()
    return txt


def check_tables(docs: list[Doc]) -> list[Item]:
    """Static craftsmanship checks for LaTeX tables (booktabs, arrows, highlighting, precision, ablation matrix, captions)."""
    items: list[Item] = []
    for doc in docs:
        for m_tbl in TABLE_ENV_RE.finditer(doc.raw):
            m_cap = CAPTION_CMD_RE.search(doc.raw, m_tbl.start(), m_tbl.end())
            cap = braced_arg(doc.raw, m_cap.end()) if m_cap else None
            if cap:
                cap_start, (cap_end, cap_text) = m_cap.start(), cap
                cap_clean = re.sub(r"\\[A-Za-z]+\*?(?:\[[^\]]*\])?", " ", cap_text)
                cap_words = re.findall(r"[A-Za-z0-9]+", cap_clean)
                if len(cap_words) < 6:
                    items.append(
                        Item(
                            "tables",
                            "info",
                            f"{doc.name}:{line_at(doc.raw, m_tbl.start())}",
                            f"[TABLE-WEAK-CAPTION] Table caption has only {len(cap_words)} words: lead with a takeaway sentence and state defaults/metrics",
                            excerpt(doc.raw, cap_start, min(cap_end, cap_start + 80)),
                        )
                    )

        for t_start, _, colspec, tbody in tabular_blocks(doc.raw):
            t_loc = f"{doc.name}:{line_at(doc.raw, t_start)}"

            if "|" in colspec:
                items.append(
                    Item(
                        "tables",
                        "warning",
                        t_loc,
                        f"[TABLE-VRULE] Tabular column spec `{colspec}` uses vertical rules (`|`): remove vertical rules and use booktabs `\\cmidrule` grouping",
                    )
                )
            if re.search(r"\\hline\b", tbody):
                items.append(
                    Item(
                        "tables",
                        "warning",
                        t_loc,
                        r"[TABLE-HLINE] Table uses `\hline`: replace with booktabs `\toprule`, `\midrule`, and `\bottomrule`",
                    )
                )
            if METRIC_HEADER_RE.search(tbody) and not ARROW_CUE_RE.search(tbody):
                items.append(
                    Item(
                        "tables",
                        "info",
                        t_loc,
                        r"[TABLE-NO-ARROW] Metric table lacks direction arrows (`$\uparrow$` / `$\downarrow$`): mark whether higher or lower is better",
                    )
                )

            raw_rows = [r.strip() for r in ROW_SEP_RE.split(tbody) if r.strip()]
            data_rows: list[list[str]] = []
            for rr in raw_rows:
                rr_clean = re.sub(r"\\(?:toprule|midrule|bottomrule|hline|cmidrule(?:\([^)]*\))?\{[^}]*\}|rowcolor\{[^}]*\}|cline\{[^}]*\})", "", rr).strip()
                if not rr_clean or "&" not in rr_clean:
                    continue
                if r"\multicolumn" in rr_clean and rr_clean.count("&") < 2:
                    continue
                cells = [c.strip() for c in rr_clean.split("&")]
                data_rows.append(cells)

            numeric_rows = [r for r in data_rows if any(CELL_DEC_NUM_RE.match(_strip_tex_cell(c)) for c in r)]
            if len(numeric_rows) >= 3 and not HIGHLIGHT_CUE_RE.search(tbody):
                items.append(
                    Item(
                        "tables",
                        "info",
                        t_loc,
                        r"[TABLE-NO-HIGHLIGHT] Numeric comparison table has no bold best-value highlighting (`\textbf{...}`): highlight best results for quick scanning",
                    )
                )

            # Check decimal consistency per column and 3+ decimal overprecision on percentage-scale values
            col_decs: dict[int, set[int]] = {}
            overprec_hit: str | None = None
            for r in numeric_rows:
                for ci, cell in enumerate(r):
                    val_s = _strip_tex_cell(cell)
                    m_num = CELL_DEC_NUM_RE.match(val_s)
                    if m_num:
                        int_part, frac_part = m_num.group(1), m_num.group(2)
                        col_decs.setdefault(ci, set()).add(len(frac_part))
                        if int(int_part) >= 10 and len(frac_part) >= 3 and overprec_hit is None:
                            overprec_hit = val_s
            if overprec_hit is not None:
                items.append(
                    Item(
                        "tables",
                        "warning",
                        t_loc,
                        f"[TABLE-PRECISION] Percentage-scale cell `{overprec_hit}` has 3+ decimal places: use consistent 1-decimal precision (e.g., 88.4)",
                    )
                )
            inconsistent_cols = [ci + 1 for ci, decs in col_decs.items() if len(decs) >= 2]
            if inconsistent_cols:
                items.append(
                    Item(
                        "tables",
                        "warning",
                        t_loc,
                        f"[TABLE-PRECISION] Inconsistent decimal places in column(s) {', '.join(map(str, inconsistent_cols))}: align every column to one decimal precision",
                    )
                )

            verbose_abl_rows = sum(1 for r in numeric_rows if r and VERBOSE_ABL_ROW_RE.match(_strip_tex_cell(r[0])))
            # Two `w/o` rows already make the common Baseline / w/o A / w/o B / Ours table.
            if verbose_abl_rows >= 2 and not CHECKMARK_CUE_RE.search(tbody):
                items.append(
                    Item(
                        "tables",
                        "warning",
                        t_loc,
                        f"[TABLE-ABLATION-VERBOSE] Ablation table repeats verbose row labels ({verbose_abl_rows} rows like `w/o ...` / `Ours + ...`): use a compact `\\checkmark` component-matrix layout",
                    )
                )
    return items


def project_status(directory: Path) -> dict[str, object]:
    """Build a deterministic status summary for .paper-stack/."""
    if not directory.is_dir():
        return {
            "initialized": False,
            "dir": str(directory),
            "next_mode": "architect",
            "reason": "no .paper-stack/ folder yet",
        }
    project_meta: dict[str, str] = {}
    proj_path = directory / "project.md"
    if proj_path.is_file():
        for line in read_text(proj_path).splitlines():
            m = re.match(r"^\s*-\s*([^:]+):\s*(.*?)\s*$", line)
            if m:
                project_meta[m.group(1).strip().lower()] = m.group(2).strip()

    claims_by_id, _ = parse_claims(directory / "claims.md")
    claim_counts: Counter[str] = Counter()
    for row in claims_by_id.values():
        st = row.get("status", "").strip().lower()
        claim_counts["retired" if st.startswith("retired:") else (st or "unknown")] += 1

    lock_ok, lock_reasons = run_gate(directory, lock_only=True)
    full_ok, full_reasons = run_gate(directory, lock_only=False)
    lock_head: dict[str, str] = {}
    if (directory / "story-lock.md").is_file():
        lock_head, _ = split_header(read_text(directory / "story-lock.md"))
    outline_head: dict[str, str] = {}
    if (directory / "outline.md").is_file():
        outline_head, _ = split_header(read_text(directory / "outline.md"))

    lint_items = lint_state(directory)
    lint_errors = [i for i in lint_items if i.level == "error"]
    lint_warnings = [i for i in lint_items if i.level == "warning"]

    def latest_report(sub: str) -> str | None:
        d = directory / sub
        if not d.is_dir():
            return None
        files = sorted(p.name for p in d.glob("*.md"))
        return files[-1] if files else None

    decisions_path = directory / "decisions.tsv"
    decision_count = 0
    if decisions_path.is_file():
        lines = [ln for ln in read_text(decisions_path).splitlines() if ln.strip()]
        decision_count = max(0, len(lines) - 1)

    if not claims_by_id:
        next_mode, reason = "architect", "claims.md is missing or empty"
    elif not (directory / "interrogation.md").is_file():
        arena_done = (directory / "arena" / "synthesis.md").is_file()
        design_text = read_text(directory / "design.md") if (directory / "design.md").is_file() else ""
        arena_skipped = "arena skipped by the researcher" in design_text.lower()
        if not arena_done and not arena_skipped:
            next_mode, reason = "arena", "claims exist; compare story candidates before interrogate (or skip arena in design.md)"
        else:
            next_mode, reason = "interrogate", "story framing exists; attack it and propose story-lock.md"
    elif not lock_ok:
        next_mode, reason = "interrogate", lock_reasons[0] if lock_reasons else "story-lock.md is not approved"
    elif not full_ok:
        next_mode, reason = "outline", full_reasons[0] if full_reasons else "outline.md is not confirmed for this lock"
    elif lint_errors:
        next_mode, reason = "verify", f"{len(lint_errors)} structural state error(s) in .paper-stack/"
    else:
        next_mode, reason = "write (or reverse-outline / unslop / verify / review / figure)", "lock approved and outline confirmed"

    return {
        "initialized": True,
        "dir": str(directory),
        "project": {
            "type": project_meta.get("type", "unknown"),
            "venue": project_meta.get("venue and format", "unknown"),
            "approver": project_meta.get("approver", "unknown"),
            "external_models": project_meta.get("external models allowed", "unknown"),
        },
        "lock": {
            "pass": lock_ok,
            "version": lock_head.get("version", "-"),
            "status": lock_head.get("status", "missing"),
            "reasons": lock_reasons,
        },
        "outline": {
            "pass": full_ok,
            "lock_version": outline_head.get("lock_version", "-"),
            "status": outline_head.get("status", "missing"),
            "reasons": full_reasons,
        },
        "claims": dict(sorted(claim_counts.items())),
        "lint_state": {
            "errors": len(lint_errors),
            "warnings": len(lint_warnings),
            "items": [asdict(i) for i in lint_items[:10]],
        },
        "latest_audit": latest_report("audits"),
        "latest_verify": latest_report("verify"),
        "latest_review": latest_report("reviews"),
        "decisions_logged": decision_count,
        "next_mode": next_mode,
        "reason": reason,
    }


def render_status(st: dict[str, object]) -> str:
    if not st["initialized"]:
        return f"# Paper Stack status\n\n- State: not initialized (`{st['dir']}` missing)\n- Next mode: `{st['next_mode']}` ({st['reason']})\n"
    proj = st["project"]
    lock = st["lock"]
    outline = st["outline"]
    claims = st["claims"]
    ls = st["lint_state"]
    lines = [
        "# Paper Stack status",
        "",
        f"- Project: {proj['type']} | {proj['venue']} | approver: {proj['approver']} | external models: {proj['external_models']}",
        f"- Story lock: v{lock['version']} ({lock['status']}) — {'PASS' if lock['pass'] else 'FAIL'}",
        f"- Outline: lock v{outline['lock_version']} ({outline['status']}) — {'PASS' if outline['pass'] else 'FAIL'}",
        f"- Claims: {', '.join(f'{k}={v}' for k, v in claims.items()) if claims else 'none'}",
        f"- State lint: {ls['errors']} error(s), {ls['warnings']} warning(s)",
        f"- Reports: audit={st['latest_audit'] or 'none'}, verify={st['latest_verify'] or 'none'}, review={st['latest_review'] or 'none'}, decisions.tsv={st['decisions_logged']} row(s)",
        f"- Next mode: `{st['next_mode']}` — {st['reason']}",
    ]
    blockers = list(lock["reasons"]) + [r for r in outline["reasons"] if r not in lock["reasons"]]
    if blockers:
        lines += ["", "## Gate blockers"] + [f"- {b}" for b in blockers]
    if ls["items"]:
        lines += ["", "## State lint findings (first 10)"]
        for item in ls["items"]:
            lines.append(f"- [{item['level']}] `{item['location']}` {item['message']}")
    return "\n".join(lines) + "\n"


DIGIT_WORDS = {
    "0": "Zero", "1": "One", "2": "Two", "3": "Three", "4": "Four",
    "5": "Five", "6": "Six", "7": "Seven", "8": "Eight", "9": "Nine",
}


def tex_macro_token(raw: str) -> str:
    """Turn arbitrary label into a valid LaTeX macro fragment (ASCII letters only)."""
    out: list[str] = []
    for part in re.split(r"[^A-Za-z0-9]+", raw):
        if not part:
            continue
        buf = []
        for ch in part:
            if ch.isdigit():
                buf.append(DIGIT_WORDS[ch])
            elif ch.isascii() and ch.isalpha():
                buf.append(ch)
        if buf:
            token = "".join(buf)
            out.append(token[0].upper() + token[1:])
    return "".join(out) or "Val"


def fmt_fixed(x: Decimal | None, decimals: int) -> str:
    if x is None:
        return "-"
    q = Decimal(1).scaleb(-decimals)
    return str(x.quantize(q, rounding=ROUND_HALF_UP))


def render_macros(tables: list[tuple[str, Table]], prefix: str, decimals: int) -> str:
    """Emit LaTeX \\newcommand definitions from CSV/TSV aggregates so numbers cannot drift."""
    pre = re.sub(r"[^A-Za-z]", "", prefix)
    lines = ["% Generated by paper_audit.py macros (verify before committing into numbers.tex)"]
    used_names: Counter[str] = Counter()

    def unique(base: str) -> str:
        name = (pre + base) if pre else (base[0].lower() + base[1:] if base else "val")
        used_names[name] += 1
        if used_names[name] == 1:
            return name
        return name + tex_macro_token(str(used_names[name]))

    for source_name, table in tables:
        lines.append(f"% Source: {source_name}")
        for s in table.stats:
            label = "".join(tex_macro_token(g) for g in s.group) + tex_macro_token(s.column)
            m_name = unique(label + "Mean")
            lines.append(f"\\newcommand{{\\{m_name}}}{{{fmt_fixed(s.mean, decimals)}}}")
            if s.sd is not None:
                sd_name = unique(label + "Sd")
                lines.append(f"\\newcommand{{\\{sd_name}}}{{{fmt_fixed(s.sd, decimals)}}}")
        for d in table.paired:
            label = (
                "".join(tex_macro_token(g) for g in d.a)
                + "Vs"
                + "".join(tex_macro_token(g) for g in d.b)
                + tex_macro_token(d.column)
            )
            diff_name = unique(label + "Diff")
            lines.append(f"\\newcommand{{\\{diff_name}}}{{{fmt_fixed(d.mean, decimals)}}}")
    return "\n".join(lines) + "\n"


# --------------------------------------------------------------------------- output


def md_cell(text: str) -> str:
    return text.replace("|", "\\|").replace("\n", " ")


def fmt_p(p: Decimal | None) -> str:
    if p is None:
        return "-"
    return "<0.0001" if p < Decimal("0.0001") else fmt(p)


def fmt(x: Decimal | None) -> str:
    if x is None:
        return "-"
    return format(x.quantize(Decimal("0.0001")).normalize(), "f")


def render_aggregates(tables: list[tuple[str, Table]]) -> str:
    out = [
        "# Group statistics",
        "",
        "Rows that share every setting column form a group: the text columns, and numeric columns named "
        "with --by. Run columns (seed, fold, run, an ID) identify the runs, and those whose values repeat "
        "pair runs across groups. sd is the sample standard deviation (n - 1).",
        "",
    ]
    for name, table in tables:
        out += [f"## {name}", ""]
        out += [line for note in table.notes for line in (f"Note: {note}.", "")]
        out += [line for problem in table.problems for line in (f"Not computed: {problem}", "")]
        if not table.stats:
            if not table.problems:
                out += ["No groups: the table needs a header row and at least one numeric column.", ""]
            continue
        head = table.keys + ["column", "n", "mean", "sd"]
        out.append("| " + " | ".join(md_cell(h) for h in head) + " |")
        out.append("|" + "---|" * len(head))
        for s in table.stats:
            cells = [md_cell(v) for v in s.group] + [md_cell(s.column), str(s.n), fmt(s.mean), fmt(s.sd)]
            out.append("| " + " | ".join(cells) + " |")
        out.append("")
        if table.pair_columns and not table.compare and table.group_count > 1:
            out += [
                f"No paired differences: name the setting whose values ran on the same {', '.join(table.pair_columns)} "
                "values with --compare, usually the method. Only the researcher can say which runs share their "
                "data and initialization.",
                "",
            ]
        if table.paired:
            out += [
                f"### Paired differences: {name}",
                "",
                f"Groups that differ only in {', '.join(table.compare)} and ran the same {', '.join(table.pair_columns)} "
                "values. A is the group with the higher mean. Each pair of runs gives one difference A − B. sd is "
                "their sample standard deviation, se = sd / √n, and the 95% CI of the mean difference uses Student's t "
                "with n − 1 degrees of freedom. The sign test p is exact and two-sided; ties are left out. "
                "\"same direction\" is no when most pairs favour B although A has the higher mean: a few large "
                "differences then drive the mean, and the interval and the sign test answer different questions "
                "(principles/scientific-rigor.md).",
                "",
                "| column | A | B | n | mean A − B | sd | se | 95% CI | A higher | B higher | sign test p | same direction |",
                "|---|---|---|---|---|---|---|---|---|---|---|---|",
            ]
            for p in table.paired:
                ci = f"{fmt(p.ci[0])} to {fmt(p.ci[1])}" if p.ci else "-"
                out.append(
                    f"| {md_cell(p.column)} | {md_cell(', '.join(p.a))} | {md_cell(', '.join(p.b))} | {p.n} | "
                    f"{fmt(p.mean)} | {fmt(p.sd)} | {fmt(p.se)} | {ci} | {p.a_higher} | {p.b_higher} | "
                    f"{fmt_p(p.sign_p)} | {'yes' if p.same_direction else 'no'} |"
                )
            out.append("")
    return "\n".join(out)


def render(sections: dict[str, list[Item]], files: list[str], warnings: list[str]) -> str:
    out = ["# paper-stack audit", "", NOTE, "", f"Files: {', '.join(files) if files else 'none'}", ""]
    for w in warnings:
        out.append(f"- Warning: {w}")
    if warnings:
        out.append("")
    out += ["## Summary", "", "| Check | Errors | Warnings | Info |", "|---|---|---|---|"]
    for name, items in sections.items():
        counts = {lvl: sum(1 for i in items if i.level == lvl) for lvl in ("error", "warning", "info")}
        out.append(f"| {name} | {counts['error']} | {counts['warning']} | {counts['info']} |")
    for name, items in sections.items():
        out += ["", f"## {name}", ""]
        if not items:
            out.append("Nothing found.")
            continue
        order = {"error": 0, "warning": 1, "info": 2}
        out += ["| Level | Location | Item | Context |", "|---|---|---|---|"]
        for i in sorted(items, key=lambda x: order[x.level]):
            out.append(f"| {i.level} | {md_cell(i.location)} | {md_cell(i.message)} | {md_cell(i.context)} |")
    return "\n".join(out) + "\n"


def emit(args: argparse.Namespace, sections: dict[str, list[Item]], docs: list[Doc], warnings: list[str]) -> int:
    files = [d.name for d in docs]
    if args.json:
        payload = {
            "note": NOTE,
            "files": files,
            "warnings": warnings,
            "checks": {k: [asdict(i) for i in v] for k, v in sections.items()},
        }
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print(render(sections, files, warnings), end="")
    has_error = any(i.level == "error" for items in sections.values() for i in items)
    return 1 if args.strict and has_error else 0


def names(values: list[str] | None) -> list[str]:
    """Column names from repeated or comma-separated --by options."""
    return [name.strip() for value in values or [] for name in value.split(",") if name.strip()]


BY_HELP = "a numeric setting column of per-run tables, such as noise_rate (repeat, or separate with commas)"
COMPARE_HELP = (
    "the setting whose values ran on the same seeds or folds, usually the method; paired differences "
    "are computed only across it (repeat, or separate with commas)"
)
MEASURE_HELP = (
    "a measurement column of per-run tables, such as accuracy; when given, only these columns are "
    "aggregated, and other numeric columns are checked for hidden settings (repeat, or separate with commas)"
)


def table_options(p: argparse.ArgumentParser) -> None:
    p.add_argument("--by", action="append", default=[], help=BY_HELP)
    p.add_argument("--compare", action="append", default=[], help=COMPARE_HELP)
    p.add_argument("--measure", action="append", default=[], help=MEASURE_HELP)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)

    def manuscript(p: argparse.ArgumentParser) -> None:
        p.add_argument("paths", nargs="+", help=".tex or .md files, or folders that contain them")
        p.add_argument("--json", action="store_true", help="print JSON instead of Markdown")
        p.add_argument("--strict", action="store_true", help="exit 1 when an error-level item is found")

    p_num = sub.add_parser("numbers", help="numbers in the manuscript")
    manuscript(p_num)
    p_num.add_argument("--sources", nargs="+", help="result files to match against (csv, json, tex, txt)")
    table_options(p_num)
    p_cite = sub.add_parser("cites", help="citation keys against .bib files")
    manuscript(p_cite)
    p_cite.add_argument("--bib", nargs="+", required=True)
    p_terms = sub.add_parser("terms", help="variants the story lock says to avoid")
    manuscript(p_terms)
    p_terms.add_argument("--lock", help="story-lock.md with a Terms table")
    p_terms.add_argument("--term", action="append", default=[], help='"use=avoid one;avoid two"')
    p_ph = sub.add_parser("placeholders", help="open [CITE: ...] and similar markers")
    manuscript(p_ph)
    p_flags = sub.add_parser("flags", help="sentence candidates for unslop rules")
    manuscript(p_flags)
    p_all = sub.add_parser("all", help="every check in one report")
    manuscript(p_all)
    p_all.add_argument("--sources", nargs="+")
    table_options(p_all)
    p_all.add_argument("--bib", nargs="+")
    p_all.add_argument("--lock")
    p_all.add_argument("--term", action="append", default=[], help='"use=avoid one;avoid two"')
    p_gate = sub.add_parser("gate", help="is the story lock approved and the outline current?")
    p_gate.add_argument("--dir", default=".paper-stack", help="the work folder (default: .paper-stack)")
    p_gate.add_argument("--lock-only", action="store_true", help="check the lock but not the outline")
    p_gate.add_argument("--section", help="the section to write, as named in the outline's `## Paragraphs:` heading")
    p_hash = sub.add_parser("hash", help="the hash to record when a lock is proposed or an outline presented")
    p_hash.add_argument(
        "file",
        help=(
            ".paper-stack/story-lock.md (with claims.md, evidence.md and interrogation.md next to it), or "
            ".paper-stack/outline.md (next to the approved story-lock.md)"
        ),
    )
    p_agg = sub.add_parser("aggregates", help="n, mean and standard deviation per group of a per-run table")
    p_agg.add_argument("tables", nargs="+", help="CSV or TSV files with a header row")
    table_options(p_agg)
    p_agg.add_argument("--json", action="store_true", help="print JSON instead of Markdown")
    p_lint = sub.add_parser("lint-state", help="structural checks across .paper-stack/ state files")
    p_lint.add_argument("--dir", default=".paper-stack", help="the work folder (default: .paper-stack)")
    p_lint.add_argument("--json", action="store_true", help="print JSON instead of Markdown")
    p_lint.add_argument("--strict", action="store_true", help="exit 1 when an error-level item is found")
    p_status = sub.add_parser("status", help="concise current-state summary of .paper-stack/")
    p_status.add_argument("--dir", default=".paper-stack", help="the work folder (default: .paper-stack)")
    p_status.add_argument("--json", action="store_true", help="print JSON instead of Markdown")
    p_macros = sub.add_parser("macros", help="LaTeX \\newcommand definitions from per-run CSV/TSV aggregates")
    p_macros.add_argument("tables", nargs="+", help="CSV or TSV files with a header row")
    table_options(p_macros)
    p_macros.add_argument("--prefix", default="", help="optional ASCII-letter prefix for macro names")
    p_macros.add_argument("--decimals", type=int, default=1, help="decimal places for formatted numbers (default: 1)")
    p_pack = sub.add_parser("pack-context", help="build an isolated context packet for a single section from .paper-stack/")
    p_pack.add_argument("--section", required=True, help="section name matching `## Paragraphs: <Section>` in outline.md")
    p_pack.add_argument("--dir", default=".paper-stack", help="the work folder (default: .paper-stack)")
    p_pack.add_argument("--out", help="optional output path (prints to stdout when omitted)")
    p_pack.add_argument("--allow-unconfirmed", action="store_true", help="allow building a context packet even when the story-lock/outline gate fails")
    p_leak = sub.add_parser("leakage", help="check for L4 Method leakage, Related Work listing, and academic formality violations")
    manuscript(p_leak)
    p_leak.add_argument("--section", required=True, help="section name (e.g. Abstract, Introduction, Related Work, Method, Conclusion)")
    p_flow = sub.add_parser("flow", help="check inter-paragraph Given-New boundaries, wall-of-text paragraphs, and em-dash overuse")
    manuscript(p_flow)
    p_tables = sub.add_parser("tables", help="check LaTeX tables for booktabs, vertical rules, arrows, bolding, decimal precision, and ablation matrix style")
    manuscript(p_tables)

    args = parser.parse_args(argv)

    if args.command in ("aggregates", "macros", "numbers", "all"):
        conflicts = role_conflicts(names(args.by), names(args.compare), names(args.measure))
        if conflicts:
            print(
                f"{', '.join(conflicts)}: named with --measure and with --by or --compare. A column is either a "
                "setting or a measurement.",
                file=sys.stderr,
            )
            return 2

    if args.command == "aggregates":
        by, compare, measure = names(args.by), names(args.compare), names(args.measure)
        files, warnings = expand(args.tables, {".csv", ".tsv"})
        tables: list[tuple[str, Table]] = []
        by_found: set[str] = set()
        for p, name in files:
            if p.suffix.lower() not in (".csv", ".tsv"):
                warnings.append(f"skipped (not .csv or .tsv): {name}")
                continue
            table = read_table(read_text(p), "\t" if p.suffix.lower() == ".tsv" else ",", by, compare, measure)
            by_found |= table.by_found
            if table.problems:
                warnings.append(f"{name}: {len(table.problems)} group(s) or column(s) not computed (see the output)")
            tables.append((name, table))
        unknown = [b for b in by + compare + measure if b.lower() not in by_found]
        if tables and unknown:
            warnings.append(f"--by, --compare or --measure names no column of these tables: {', '.join(unknown)}")
        for w in warnings:
            print(f"Warning: {w}", file=sys.stderr)
        if not tables:
            print("No .csv or .tsv files found.", file=sys.stderr)
            return 2
        if args.json:
            payload = [
                {
                    "file": name,
                    "groups": [
                        {"group": dict(zip(s.keys, s.group)), "column": s.column, "n": s.n, "mean": fmt(s.mean), "sd": fmt(s.sd)}
                        for s in table.stats
                    ],
                    "paired": [
                        {
                            "column": d.column,
                            "a": dict(zip(table.keys, d.a)),
                            "b": dict(zip(table.keys, d.b)),
                            "n": d.n,
                            "mean": fmt(d.mean),
                            "sd": fmt(d.sd),
                            "se": fmt(d.se),
                            "ci95": [fmt(d.ci[0]), fmt(d.ci[1])] if d.ci else None,
                            "a_higher": d.a_higher,
                            "b_higher": d.b_higher,
                            "sign_test_p": fmt_p(d.sign_p),
                            "same_direction": d.same_direction,
                        }
                        for d in table.paired
                    ],
                    "paired_by": table.pair_columns,
                    "compared": table.compare,
                    "not_computed": table.problems,
                    "notes": table.notes,
                }
                for name, table in tables
            ]
            print(json.dumps(payload, ensure_ascii=False, indent=2))
        else:
            print(render_aggregates(tables), end="")
        return 0

    if args.command == "macros":
        if args.decimals < 0 or args.decimals > 6:
            print("--decimals must be between 0 and 6.", file=sys.stderr)
            return 2
        by, compare, measure = names(args.by), names(args.compare), names(args.measure)
        files, warnings = expand(args.tables, {".csv", ".tsv"})
        tables: list[tuple[str, Table]] = []
        for p, name in files:
            if p.suffix.lower() not in (".csv", ".tsv"):
                warnings.append(f"skipped (not .csv or .tsv): {name}")
                continue
            tables.append((name, read_table(read_text(p), "\t" if p.suffix.lower() == ".tsv" else ",", by, compare, measure)))
        for w in warnings:
            print(f"Warning: {w}", file=sys.stderr)
        if not tables:
            print("No .csv or .tsv files found.", file=sys.stderr)
            return 2
        print(render_macros(tables, args.prefix, args.decimals), end="")
        return 0

    if args.command == "lint-state":
        items = lint_state(Path(args.dir))
        if args.json:
            print(json.dumps({"note": NOTE, "sections": {"lint-state": [asdict(i) for i in items]}}, ensure_ascii=False, indent=2))
        else:
            print(render({"lint-state": items}, [args.dir], []), end="")
        if args.strict and any(i.level == "error" for i in items):
            return 1
        return 0

    if args.command == "status":
        st = project_status(Path(args.dir))
        if args.json:
            print(json.dumps(st, ensure_ascii=False, indent=2))
        else:
            print(render_status(st), end="")
        return 0

    if args.command == "pack-context":
        state_dir = Path(args.dir)
        if args.out:
            out_err = validate_pack_out_path(Path(args.out), state_dir)
            if out_err is not None:
                print(out_err, file=sys.stderr)
                return 2
        packet, err = pack_context(state_dir, args.section, allow_unconfirmed=args.allow_unconfirmed)
        if err is not None or packet is None:
            print(err or "Failed to build context packet.", file=sys.stderr)
            return 1
        if args.out:
            out_path = Path(args.out)
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(packet, encoding="utf-8")
            print(f"Wrote isolated context packet to {out_path}")
        else:
            print(packet, end="")
        return 0

    if args.command == "hash":
        path = Path(args.file)
        if not path.is_file():
            print(f"Not a file: {path}", file=sys.stderr)
            return 2
        if path.name == "outline.md":
            value = outline_hash(path)
            if value is None:
                print(
                    f"story-lock.md next to {path} has no recorded hash: the outline's hash covers the lock "
                    "it was made for. Propose the lock and get it approved first.",
                    file=sys.stderr,
                )
                return 2
            print(value)
            return 0
        if path.name != "story-lock.md":
            print("hash takes .paper-stack/story-lock.md or .paper-stack/outline.md", file=sys.stderr)
            return 2
        value = lock_hash(path)
        if value is None:
            print(f"claims.md and evidence.md must sit next to {path}: the lock's hash covers them. Run architect first.", file=sys.stderr)
            return 2
        problem = proposal_problem(path)
        if problem:
            print(f"Not hashed: {problem}.", file=sys.stderr)
            return 2
        print(value)
        return 0

    if args.command == "gate":
        ok, reasons = run_gate(Path(args.dir), args.lock_only, args.section)
        print("GATE: PASS" if ok else "GATE: FAIL")
        for r in reasons:
            print(f"- {r}")
        if ok:
            scope = read_scope(split_header(read_text(Path(args.dir) / "story-lock.md"))[1])
            print(describe_scope(scope) if scope else "")
        return 0 if ok else 1

    docs, warnings = load_docs(args.paths)
    if not docs:
        print("No .tex or .md files found.", file=sys.stderr)
        for w in warnings:
            print(f"- {w}", file=sys.stderr)
        return 2

    terms: list[tuple[str, list[str]]] = []
    if getattr(args, "lock", None):
        lock = Path(args.lock)
        if not lock.is_file():
            print(f"Lock not found: {lock}", file=sys.stderr)
            return 2
        terms = read_terms(lock)
        if not terms:
            warnings.append(f"no Terms table rows in {lock}")
    for spec in getattr(args, "term", []) or []:
        use, _, avoid = spec.partition("=")
        terms.append((use.strip(), [v.strip() for v in avoid.split(";") if v.strip()]))

    sections: dict[str, list[Item]] = {}
    if args.command in ("numbers", "all"):
        sections["numbers"], w = check_numbers(docs, args.sources, names(args.by), names(args.compare), names(args.measure))
        warnings += w
    if args.command == "cites" or (args.command == "all" and args.bib):
        sections["cites"], w = check_cites(docs, args.bib)
        warnings += w
    if args.command == "terms" or (args.command == "all" and terms):
        if args.command == "terms" and not terms:
            print("Give --lock or --term.", file=sys.stderr)
            return 2
        sections["terms"] = check_terms(docs, terms)
    if args.command in ("placeholders", "all"):
        sections["placeholders"] = check_placeholders(docs)
    if args.command in ("flags", "all"):
        sections["flags"] = check_flags(docs)
    if args.command == "leakage":
        sections["leakage"] = check_leakage(docs, args.section)
    if args.command == "flow":
        sections["flow"] = check_flow(docs)
    if args.command == "tables":
        sections["tables"] = check_tables(docs)
    return emit(args, sections, docs, warnings)


if __name__ == "__main__":
    sys.exit(main())
