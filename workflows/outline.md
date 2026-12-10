# Outline (L3 — Logic Skeleton Lock)

Design and lock the **Logic Skeleton**—each section's zoom ceiling, negative constraints, 1-sentence paragraph claims (`Topic sentence`), and explicit inter-paragraph transitions (`Bridge`)—from the approved story lock before any prose exists. An outline is cheap to change; prose is not.

Read first: `principles/storytelling.md`, `principles/reader-load.md`, `references/state-files.md`, `references/section-contracts.md`. If `references/exemplar-patterns.md` or `.paper-stack/exemplar-patterns.md` exists, read it too.

## Gate

Run `python3 -I -B <skill folder>/scripts/paper_audit.py gate --lock-only` from the paper project root. If it fails, stop and report its reasons.

## Steps

1. Read `story-lock.md`, `claims.md`, `evidence.md` and `project.md` (venue, page limit, thesis or paper). When the lock's Scope names sections, outline only those sections, and use only the claims it lists. The gate rejects an outline that goes beyond them.
2. **Sections & Contracts.** For each section or chapter, fill `## Sections` with its context, content, conclusion, claim IDs, figures/tables, page budget, **`Max zoom`** (`L1`–`L4`), and **`Negative constraints`** copied/adapted from `references/section-contracts.md`. `Abstract`, `Introduction`, and `Related Work` MUST have `Max zoom: L3` (never `L4`).
3. **Paragraphs (Logic Skeleton).** For each section, write a `## Paragraphs: <Section>` table with one row per paragraph:
   - `ID`, `Role`
   - `Topic sentence`: the exact 1-sentence claim this paragraph establishes (`1 paragraph = 1 topic sentence`).
   - `Bridge`: the explicit logical link explaining *why* the next paragraph follows (e.g., `Contrast / Problem:`, `Root cause:`, `Insight / Pivot:`, `Concretization:`, `Contrastive boundary:`). Use `-` only for the last paragraph of the section.
   - `Given`, `New`, `Claims and evidence`, `Ends with`, `Next`.
   Fit the roles to this paper, while ensuring **Introduction** walks a non-specialist reader patiently through the **5-beat funnel** (4–5+ paragraphs, never a 2–3 paragraph jump from topic straight to method): (1) Topic & real-world motivation (`L1`), (2) Dominant paradigm & concrete setup (`L1→L2`), (3) Specific failure mode & intuitive root cause (`L2`), (4) Key insight & why it resolves that cause (`L2→L3`), (5) Conceptual approach, contributions, and empirical payoff (`L3`).
4. **Check the Logic Skeleton.**
   - Every paragraph has one clear `Topic sentence`, its `Given` was established earlier, and every non-final `Bridge` states a valid causal/logical necessity (no unstated premises or causal reversals).
   - No paragraph in `Abstract`, `Introduction`, or `Related Work` plans `L4` implementation details (equations, loss breakdowns, module internals, hyperparameters).
   - Every `Related Work` paragraph is organized around an explicit taxonomy/comparison axis with a 1–2 sentence contrastive boundary at subsection end—never sequential paper listing (`A did X. B did Y.`).
   - Every contribution in the lock appears in the introduction and is shown in a results paragraph, in the same order.
   - The introduction tells each thread in the lock in order: observation, rationale and question, solution, result. With two threads, it says how they connect.
   - Each thread's question has a results paragraph whose comparison answers it and says how far the answer goes. A mechanism thread's paragraph also shows how the test rules out the competing explanation.
   - Each results paragraph covers one comparison: what changed, against which base, under which setting. The order lets the reader tell which change produced which result.
   - A result that limits a claim has a paragraph right after the result it limits, and the scope it sets appears where the claim is first made (`principles/storytelling.md`, "Results that limit the claim").
   - No zig-zag: each topic other than the central idea lives in one place. Each explanation has one home, and other places refer to it briefly.
   - Every claim used is `supported`, or the paragraph uses the narrowed wording from `claims.md`.
   - Terms and symbols are defined at first need (`principles/reader-load.md`).
   - The abstract plan tells the whole story: context, gap, approach, the key result with its number, and what it means, staying within `L1 → L2 → L3` without `L4` method leakage.
   - Figure 1 carries the central message, and the conclusion avoids a weak "Future work" shopping list (Freeman).
   - The limitations have a home.
5. **Write & Static Lint.** Write `outline.md` with `lock_version` equal to the lock's `version`, `status: draft` and `confirmed: -`. Run:
   ```sh
   python3 -I -B <skill folder>/scripts/paper_audit.py lint-state --strict
   ```
   Fix every `error` (missing `Topic sentence`, missing `Bridge`, dangling `Next` ID, invalid `Max zoom`, blocked claim IDs) before recording its hash ("Presenting" in the `outline.md` section of `references/state-files.md`).
6. **Present the Logic Skeleton View & Ask for Confirmation.** Show the researcher a clean plain-text **Logic Skeleton** across all planned sections so they can audit every `Bridge` and eliminate logical leaps *before* drafting begins:
   ```text
   ### Introduction (Max zoom: L3)
   [P-intro-1] Claim: <Topic sentence>
     └─ Bridge (<relation>): <why P-intro-2 follows>
   [P-intro-2] Claim: <Topic sentence>
     └─ Bridge (<relation>): <why P-intro-3 follows>
   ```
   Ask the approver named in `project.md`, in plain text, to confirm or edit the Logic Skeleton / outline for lock version N, and to name the version when they confirm it. Record a confirmation only as "Confirmation" in `references/state-files.md` describes. A later change to the outline breaks its hash and needs a new confirmation.
7. When the lock version changes, list the prose written under the old version. It is stale until it is checked against the new lock's claims and terms.

## Output

`outline.md`. In the reply, give:

- The plain-text **Logic Skeleton** view (Topic sentences + Bridges) for researcher review.
- The section budget, `Max zoom`, and `Negative constraints` summary.
- Any contribution that has no results paragraph.
- Any claim the outline needed that is not `supported`.
- The request for plain-text confirmation naming lock version N.

The next mode is `write`.
