# Reverse-Outline Audit (L3)

Audit drafted prose in a **separate context** before polishing sentences (`unslop`). Extracting the actual paragraph-by-paragraph argument without seeing the author's notes catches broken causal chains, Method leakage into front-matter sections, and unstructured Related Work listings that the drafting session is blind to.

Read first: `references/state-files.md`, `references/section-contracts.md`, `references/hosts.md`. A lock is not required (runs on any draft; diffs against `outline.md` when present).

Before starting, open a phase checklist (`references/hosts.md`): Mechanical pass, Isolated audit, Skeleton diff, Output.

## Step 1: Mechanical pre-pass (deterministic)

Run from the paper project root on the drafted section(s):

```sh
python3 -I -B <skill folder>/scripts/paper_audit.py leakage <file> --section "<Section>"
python3 -I -B <skill folder>/scripts/paper_audit.py flow <file>
python3 -I -B <skill folder>/scripts/paper_audit.py tables <file>
```

Keep the mechanical output for the parent reconciliation step. Do NOT hand it to the isolated auditor, so the auditor forms an independent reading.

## Step 2: Separate-context Reverse-Outline Auditor

The auditor MUST run outside the drafting context so it cannot fill logical gaps from prior conversation or author notes:

- **Preferred:** Outside-session CLI judge (`references/hosts.md`) launched from an empty directory with ONLY the prompt below, `references/section-contracts.md`, and the drafted section text.
- **Fallback:** A fresh read-only subagent (`fork_turns="none"` in Codex; fresh `general-purpose` Agent in Claude Code) starting with `Read <skill folder>/references/worker.md before anything else.` and permitted to read ONLY the drafted section file(s) and `references/section-contracts.md`—never `.paper-stack/outline.md`, `.paper-stack/story-lock.md`, or method notes. Record the isolation level in the audit report.

Give the auditor this exact 3-part mechanical task:

1. **Reverse Outline & Logical Gaps (Causal Chain):**
   - For every paragraph in reading order, write a single sentence stating the **actual claim** the paragraph makes (strictly from the text, never assumed author intent).
   - List every inter-paragraph boundary where a premise is missing, causality is reversed, or the topic jumps abruptly (violating Given-New continuity from paragraph $k-1$'s closing concept to paragraph $k$'s first sentence).
2. **Method Leakage Extraction (Zoom Level violation):**
   - For Abstract, Introduction, and Related Work, extract verbatim (with `file:line`) every sentence that leaks `L4` implementation details (equations, loss decompositions, module internals, step-by-step pipelines, hyperparameters) or violates `references/section-contracts.md` (including Related Work explaining our method beyond 1–2 contrastive sentences at the end of a subsection).
3. **Related Work Listing Detection:**
   - Flag every Related Work paragraph that degrades into sequential paper enumeration (`A did X. B did Y.`) lacking a comparison axis, synthesis across works, or explicit structural contrast with our approach.
4. **Method Equation Bloat & Results "So What?" Check:**
   - For Method, flag boilerplate display equations that obscure the 1–3 core novel mechanisms.
   - For Results and Ablation, flag paragraphs that merely recite table numbers without stating a clear comparative delta or concluding takeaway ("So what?").
5. **Non-Specialist Onboarding & Funnel Completeness (Abstract & Introduction):**
   - Check whether a reader outside the micro-subfield is walked patiently through all 5 beats: (1) plain-language topic & why it matters, (2) dominant paradigm, (3) concrete failure mode & intuitive root cause, (4) key insight & why it fixes the cause, (5) conceptual approach & empirical payoff. Flag any skipped beat or abrupt jump from "Task X is important" directly to "We propose Y" as a major L3 gap.

## Step 3: Parent reconciliation & Skeleton Drift check

Back in the main session:

1. If `.paper-stack/outline.md` exists, compare the auditor's extracted 1-sentence paragraph claims and transitions against the locked `Topic sentence` and `Bridge` rows in `outline.md`:
   - Flag any **Skeleton Drift** (reordered, dropped, merged, or drifted paragraph claims, or a broken `Bridge`).
2. Merge confirmed hits from Step 1 (`leakage` and `flow`) and Step 2 (auditor) into Findings (`### F<n> [L3 · major|minor] ...`), each with a checkable `- Evidence:` line quoting `file:line` or `outline.md` row ID.
3. Never silently rewrite prose in this mode. Report findings so fixes happen at the right layer (`outline` if the skeleton itself is flawed; `write` if prose drifted from a sound skeleton).

## Output

Write `.paper-stack/audits/YYYY-MM-DD.md` (following `references/state-files.md`), then run `python3 -I -B <skill folder>/scripts/paper_audit.py lint-state` to confirm every Finding has checkable evidence. Include:

- Isolation level used (outside-session judge, read-only fresh worker, or sequential fallback).
- The extracted reverse outline (1 sentence per paragraph) and Skeleton Diff summary (when `outline.md` exists).
- Findings grouped by category: (1) Causal Chain / Given-New breaks, (2) Method Leakage / Zoom violations, (3) Related Work listing, (4) Skeleton Drift.
- Mechanical `leakage` and `flow` appendix.

Next mode: if major L3 findings exist, return to `outline` (skeleton flaw) or `write` (prose drift / leakage). If clean, proceed to `unslop`, then `verify`.
