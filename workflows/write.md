# Write (L4 — Context-Isolated Drafting)

Draft prose for sections of a confirmed Logic Skeleton (`outline.md`), one paragraph at a time, inside a strict section context boundary and at the strength the evidence allows.

Read first: `principles/academic-writing.md`, `principles/reader-load.md`, `references/state-files.md`, `references/section-contracts.md`, `references/table-and-figure-patterns.md`, `references/rewrite-examples.md`, `references/hosts.md`. If `references/exemplar-patterns.md` or `.paper-stack/exemplar-patterns.md` exists, read it too.

## Gate

Run `python3 -I -B <skill folder>/scripts/paper_audit.py gate --section "<Section>"` from the paper project root, with the section named as in its `## Paragraphs: <Section>` heading in the outline. It verifies that the lock is approved and unchanged together with `claims.md`, `evidence.md` and the files `evidence.md` names, that the outline is confirmed for this lock, that the section's Logic Skeleton passes static checks (`Topic sentence`, `Bridge`, `Next`, `Max zoom`), and that the section and its claims are within the lock's scope. If it fails, stop, report its reasons, and name the mode that fixes them.

## Steps

1. **Build the isolated context packet (mandatory).** Run from the paper project root:
   ```sh
   python3 -I -B <skill folder>/scripts/paper_audit.py pack-context --section "<Section>" --out .paper-stack/briefs/<slug>.md
   ```
   This deterministically extracts ONLY the section's `outline.md` rows, Logic Skeleton, `Max zoom`, `Negative constraints`, `story-lock.md` Central Claim & Terms, and the exact `claims.md` / `evidence.md` rows cited by that section—stripping raw method notes, unrelated sections, and raw logs.

2. **Enforce context isolation for front-matter sections (`Abstract`, `Introduction`, `Related Work`).**
   - Spawn a **fresh isolated writer subagent** (`references/hosts.md`: `fork_turns="none"` in Codex, fresh `general-purpose` Agent in Claude Code) starting with `Read <skill folder>/references/worker.md before anything else.`
   - Give the writer ONLY:
     - `.paper-stack/briefs/<slug>.md`
     - `<skill folder>/principles/academic-writing.md`, `<skill folder>/principles/reader-load.md`, `<skill folder>/references/section-contracts.md`
     - The target output file path (or ask it to return the drafted section text).
   - Explicitly forbid the writer from reading `sections/method.*`, method notes, raw training logs, or any other `.paper-stack/` file not listed in its brief.
   - If the host does not support subagents, follow the Sequential Protocol in `references/hosts.md`, rely strictly on `.paper-stack/briefs/<slug>.md`, and record `Lower isolation: drafted in main session` in the reply.
   - For `Method`, `Experiments`, and `Results`, also pass the grounded method notes or result files named in `evidence.md` as needed.

3. **Draft each paragraph under these constraints:**
   1. **Immutable Logic Skeleton:** Never reorder, merge, or drop paragraphs, never alter a `Topic sentence`'s core claim, and never change the logical direction of a `Bridge`.
   2. **Paragraph-boundary Given-New chaining:** For paragraph $k \ge 2$, sentence 1 MUST pick up the closing concept, problem, or conclusion from paragraph $k-1$'s `Ends with` / final sentence, fulfilling the locked `Bridge`. Carry over the concept/noun organically instead of bolting on empty connectives (`Moreover,`, `Furthermore,`) to mask a topic jump (`principles/academic-writing.md`, "Across paragraph boundaries").
   3. **Role-clear opening, Given-to-New order, role-fitting close:** The opening sentence also makes the paragraph's role clear, as its row in the outline sets it ("Paragraphs" in `principles/academic-writing.md`). A results paragraph says what is compared, under which setting, and where it is shown. A method paragraph names the component or the object it works on. An introduction paragraph starts from context the reader shares. Inside the paragraph, start sentences with what the reader already holds and end them with what is new. End with what the role calls for: for a result, the difference and how far it holds; for a method, what the step assumes or the marked reason for a design choice; for an introduction paragraph, the gap or the way this paper fills it.
   4. **Zoom Level & Negative Constraints:** Respect `Max zoom` and `Negative constraints` in the brief (`references/section-contracts.md`).
      - **Introduction:** Progress strictly `L1 → L2 → L3`. Dropping to `L4` (equations, loss decompositions, module internals, hyperparameters, detailed pipelines) is a failure.
      - **Related Work:** Organize strictly by comparison/taxonomy axes; restrict mentions of our method to 1–2 contrastive sentences at the end of each subsection; never enumerate papers (`A did X. B did Y.`).
      - **Method:** Reserve numbered display equations strictly for the 1–3 core novel mechanisms. Keep standard off-the-shelf blocks (`LayerNorm`, `MLP`, `Softmax`, standard `CrossEntropy`/`MSE`, linear projections) in concise prose/inline notation. For each core mechanism, follow **Intuition → Equation → Figure pointer** (Black 2024; Huang).
      - **Results & Ablation:** Tables hold exact numbers; prose delivers the **claim/question, delta/magnitude, and "So what?"**. Never recite 5+ raw decimals from a table in one sentence or write percentages, point deltas, or 0–100 scores with 2+ decimal places in prose. Format LaTeX tables per `references/table-and-figure-patterns.md` (`booktabs` with zero vertical rules, `\checkmark` component matrix for ablations, `\uparrow`/`\downarrow` arrows, gray default row, bold best, takeaway-first caption).
   5. **Evidence-calibrated wording:** Word each claim by its row in `claims.md` (`as claimed` when `supported`, otherwise its `Allowed wording`). If `Allowed wording` is empty, write `[EVIDENCE: decided wording for C<n>]` and report it. Keep design, observation and explanation apart: say what was changed and what was measured, against what, and mark an explanation that no analysis isolates ("Design, observation and explanation" in `principles/academic-writing.md`). Take every number from `evidence.md` or the cited result file, never from memory or an older draft. Cite only keys that exist in the `.bib`, or add an entry as "Citations" in `principles/scientific-rigor.md` allows. Otherwise write `[CITE: ...]`. Never use contractions (`don't`, `can't`), exclamation marks (`!`), or citation-as-subject (`\cite{...} showed`).
   6. **One comparison per results paragraph:** A result that limits the claim goes right after the result it limits, not only into the limitations (`principles/storytelling.md`, "Results that limit the claim").

4. **Post-draft check (mandatory).** After the section, compare it with its outline rows: each paragraph does its role and nothing else, and only the lock's terms are used. Then run:
   ```sh
   python3 -I -B <skill folder>/scripts/paper_audit.py leakage <drafted file> --section "<Section>"
   python3 -I -B <skill folder>/scripts/paper_audit.py flow <drafted file>
   python3 -I -B <skill folder>/scripts/paper_audit.py tables <drafted file>
   python3 -I -B <skill folder>/scripts/paper_audit.py terms <drafted file> --lock .paper-stack/story-lock.md
   ```
   Resolve confirmed `L4` leakage, formality violations, term drift, or broken paragraph boundaries before finishing.

5. Write into the file the researcher names. If they prefer not to touch the manuscript, write `.paper-stack/drafts/<section>.tex`.
6. Prose written under an older lock version is stale. Before reusing it, check it against the current lock's claims and terms.

## Stop instead of improvising

- **The Logic Skeleton looks wrong** (a missing step, broken Bridge, or a paragraph without a role): stop and report it as an L3 finding. Do not reorder the story yourself.
- **Drafting requires dropping below `Max zoom`** (e.g., an Introduction paragraph cannot be written without `L4` math/implementation details): stop and report it as an L3 finding to move that detail to Method.
- **A paragraph needs something the evidence lacks** (a claim, a number, related work, or an experimental detail): write the marker (`[CITE: ...]`, `[EVIDENCE: ...]`, `[NUMBER: ...]`) and report it. Do not fill it in.
- **The lock looks wrong:** report it. A new lock version needs the researcher's approval.

## Output

The drafted section. In the reply, list:

- Isolation level used (fresh isolated worker vs. sequential fallback) and context packet path.
- The paragraphs written.
- Summary of static `leakage`, `flow`, `tables`, and `terms` checks.
- The markers still open.
- Any deviation from the outline, with its reason.

The next mode is `reverse-outline` (separate-context L3 audit), then `unslop`, then `verify`.
