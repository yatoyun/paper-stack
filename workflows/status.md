# Status (session resume & catch-up)

Reconstruct where this paper project stands in one tight, scannable brief so the researcher can resume after days away or across chats. Adapted from pstack's `recall` and `ketchup` skills.

Read first: `references/state-files.md`. Keep this mode read-only.

## Steps

1. Run the deterministic status script from the paper project root:

   ```sh
   python3 -I -B <skill folder>/scripts/paper_audit.py status
   ```

2. If manuscript files exist (as listed in `project.md`), optionally run `paper_audit.py placeholders <manuscript>` to count remaining `[CITE: ...]`, `[EVIDENCE: ...]`, `[NUMBER: ...]` markers.
3. If `.paper-stack/decisions.tsv` exists, read its last 5 rows to capture recent pivots.
4. Check for any pending approvals or unresolved `critical`/`major` findings in `interrogation.md`, `audits/`, `verify/`, or `reviews/`.

## Output contract

Keep the reply under one screen unless many pending decisions require detail. Use plain words and lead with what waits on the researcher:

- **Waiting on you:** list every decision only the researcher can make (e.g., approving story lock vN, confirming outline Logic Skeleton, resolving critical Finding F3, picking a figure candidate), framed with options, gain/cost, evidence and your pick so they can decide from this reply alone. Write "Nothing waiting on you" when none exist.
- **Capsule:** at most 5 bullets (venue/type, lock version & gate status, outline status, claim counts by status, open markers & lint-state errors).
- **Sections / threads:** one line per planned section with a clear tag: `[locked, not outlined]`, `[outlined, not drafted]`, `[drafted]`, `[audited]`, `[stale — old lock]`, `[verified]`.
- **Recent decisions:** the last 3–5 entries from `decisions.tsv` (when present).
- **Next move:** the single most useful next command to run, ready to copy-paste.
