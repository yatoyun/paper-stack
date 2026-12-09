# Outline (L3)

Design what each section and each paragraph must make the reader understand, and in what order, from the approved lock. An outline is cheap to change; prose is not.

Read first: `principles/storytelling.md`, `principles/reader-load.md`, `references/state-files.md`. If `references/exemplar-patterns.md` or `.paper-stack/exemplar-patterns.md` exists, read it too.

## Gate

Run `python3 -I -B <skill folder>/scripts/paper_audit.py gate --lock-only` from the paper project root. If it fails, stop and report its reasons.

## Steps

1. Read `story-lock.md`, `claims.md`, `evidence.md` and `project.md` (venue, page limit, thesis or paper). When the lock's Scope names sections, outline only those sections, and use only the claims it lists. The gate rejects an outline that goes beyond them.
2. **Sections.** For each section or chapter, write its context, content and conclusion, the claim IDs it carries, its figures and tables, and a page budget that fits the limit.
3. **Paragraphs.** For each section, write a `## Paragraphs: <Section>` table with one row per paragraph: ID, role, what the reader should understand, Given, New, claims and evidence, what it ends with, and the next paragraph. Fit the roles to this paper. A typical introduction (background, existing approaches, gap, insight, method, contributions) is an example, not a template.
4. **Check the plan.**
   - Each paragraph has one message, and its Given was established earlier.
   - Every contribution in the lock appears in the introduction and is shown in a results paragraph, in the same order.
   - The introduction tells each thread in the lock in order: observation, rationale and question, solution, result. With two threads, it says how they connect.
   - Each thread's question has a results paragraph whose comparison answers it and says how far the answer goes. A mechanism thread's paragraph also shows how the test rules out the competing explanation.
   - Each results paragraph covers one comparison: what changed, against which base, under which setting. The order lets the reader tell which change produced which result.
   - A result that limits a claim has a paragraph right after the result it limits, and the scope it sets appears where the claim is first made (`principles/storytelling.md`, "Results that limit the claim").
   - No zig-zag: each topic other than the central idea lives in one place. Each explanation has one home, and other places refer to it briefly.
   - Every claim used is `supported`, or the paragraph uses the narrowed wording from `claims.md`.
   - Terms and symbols are defined at first need (`principles/reader-load.md`).
   - The abstract plan tells the whole story: context, gap, approach, the key result with its number, and what it means.
   - Figure 1 carries the central message.
   - The limitations have a home.
5. Write `outline.md` with `lock_version` equal to the lock's `version`, `status: draft` and `confirmed: -`. When it is ready, record its hash ("Presenting" in the `outline.md` section of `references/state-files.md`).
6. Ask the approver named in `project.md`, in plain text, to confirm or edit the outline for lock version N, and to name the version when they confirm it. Record a confirmation only as "Confirmation" in that section describes. A later change to the outline breaks its hash, and needs a new confirmation.
7. When the lock version changes, list the prose written under the old version. It is stale until it is checked against the new lock's claims and terms.

## Output

`outline.md`. In the reply, give:

- The section budget.
- Any contribution that has no results paragraph.
- Any claim the outline needed that is not `supported`.
- The request for confirmation.

The next mode is `write`.
