# Section contracts: Context Isolation, Zoom Levels & Negative Constraints

Every section has one job. Passing raw method notes and full experimental logs when drafting Abstract, Introduction, or Related Work pulls the model into writing implementation specifications everywhere ("context gravity"). This contract separates what each section may see, what zoom level it may reach, and what it must exclude.

## Zoom levels (L1 to L4)

| Level | Scope | What belongs here |
|-------|-------|-------------------|
| `L1` | Field problem | Why the task/domain matters and what real-world or scientific problem is at stake. |
| `L2` | Paradigm limitation | Why existing approaches fail structurally and which shared assumption causes the failure. |
| `L3` | Conceptual design | Core insight, which assumption is relaxed, what changes conceptually, and what contributions/results follow (*Why* and *What*, never *How*). |
| `L4` | Implementation and math | Equations, loss decompositions, module internals, step-by-step algorithms, architectural specs, hyperparameters, and training recipes. |

**Hard rule for Abstract, Introduction, and Related Work:** Dropping to `L4` is a structural failure (L3 finding), not a stylistic choice. `Method` is the sole home for `L4` design details.

**Equal-and-opposite rule (Anti-Jump Scaffolding):** Staying at `L1 → L2 → L3` never means being terse or abrupt. Treat the reader as an intelligent guest from an adjacent subfield (Freeman; Durand): define the topic in plain terms, explain *how* current methods work and *why* they break down intuitively, and build the causal bridge to the insight before introducing our approach.

## Per-section contract

| Section | Role | Allowed inputs (`pack-context`) | Negative constraints (Forbidden content) | Max zoom |
|---------|------|---------------------------------|------------------------------------------|----------|
| **Abstract** | Walk any general CV/ML reader through the same **5-beat funnel** as the Introduction, about one sentence per beat (beats 2 and 3 may share one): (1) Topic & motivation → (2) Dominant paradigm → (3) Failure mode & root cause → (4) Key insight → (5) Conceptual approach & empirical payoff, without skipping a beat | Plain-language topic/motivation, concrete root cause of prior-work failure, core insight, conceptual approach, headline numbers (from cited `claims.md` / `evidence.md` rows), `Terms` table | Jumping straight to "We propose..." in sentence 1 without grounding the topic/problem; architecture details, internal module names, loss decompositions, hyperparameters, undefined acronyms | `L3` |
| **Introduction** | Patiently onboard a non-specialist reader (`L1 → L2 → L3`) through the **5-beat funnel**: (1) Topic & real-world motivation, (2) Dominant paradigm & concrete setup, (3) Specific failure mode & intuitive root cause, (4) Key insight & why it fixes that cause, (5) Conceptual approach, contributions (max 3), and headline payoff | Topic background, concrete failure intuition, root cause of prior failures, core Insight, conceptual solution, Contributions (max 3), headline scope/result, `Terms`, locked `outline.md` rows for Introduction | Skipping topic onboarding or jumping straight from "Task X is important" to "We propose Y"; *How* (implementation procedures), display equations/formulas, loss breakdowns, module internals, hyperparameters, detailed pipeline walkthroughs, "In this section we..." roadmaps in short conference papers | `L3` |
| **Related Work** | Draw taxonomy axes and structural boundaries between prior paradigms and this work | Prior-work list/notes, explicit comparison/taxonomy axes, 1-sentence structural difference from our approach per axis, `Terms`, locked `outline.md` rows for Related Work | Explaining how our method works (mentions of our approach are restricted to 1–2 contrastive sentences at the end of each subsection); unstructured paper listing (`A did X. B did Y.`) without comparison axes | `L3` |
| **Method** | Sole home for formalization, procedure, and design assumptions. Give the intuition before the math; reserve numbered display equations for the 1–3 core novel mechanisms, each paired with its plain-language intuition and a figure pointer | Locked `outline.md` rows for Method, method notes, symbol table, `Terms`, relevant `method` / `mechanism` claims | Numbered display equations for standard off-the-shelf operations (`LayerNorm`, `MLP`, `Softmax`, `ReLU`/`GELU`, linear projections, standard cross-entropy/MSE), which stay in prose or inline notation; repeating long motivational background from Introduction; presenting untested design intent as an established mechanism | `L4` |
| **Experiments / Results / Ablation** | Answer each thread's question with controlled comparisons, variance, and limiting results. Tables hold the exact numbers; each paragraph opens with the question or the finding, gives the key delta at 1-decimal precision, and closes with the "So what?": what the result confirms, narrows, or refutes | Locked `outline.md` rows, cited `claims.md` / `evidence.md` rows, result tables, `Terms` | Reciting table cells in prose (5+ numbers in one sentence, percentages or scores with 2+ decimal places); numeric paragraphs without an interpretation; re-explaining Method internals (use at most a one-clause reminder pointing to Sec. X); mixing multiple comparisons in one paragraph | `L4` (setup/metrics only; no method re-spec) |
| **Discussion / Conclusion** | Synthesize how the gap was filled, bounds of interpretation, limitations, and field implications | Locked `outline.md` rows, `story-lock.md`, limiting results and caveats from `evidence.md` | Verbatim Abstract repetition; introducing new unverified claims or new method details; ending with a weak "Future work" shopping list of unimplemented ideas (Freeman) | `L3` |

## Mechanical enforcement

1. **Deterministic context packing:** Before drafting any section in `workflows/write.md`, build its isolated packet via:
   ```sh
   python3 -I -B <skill folder>/scripts/paper_audit.py pack-context --section "<Section>" --out .paper-stack/briefs/<slug>.md
   ```
   For `Abstract`, `Introduction`, and `Related Work`, the writer runs in a fresh isolated subagent (`references/hosts.md`, `fork_turns="none"` in Codex) that reads ONLY this packet, `principles/academic-writing.md`, `principles/reader-load.md`, and this file—never raw method notes, `sections/method.*`, or raw training logs.
2. **Static leakage and flow checks:** After drafting `Abstract`, `Introduction`, or `Related Work`, run:
   ```sh
   python3 -I -B <skill folder>/scripts/paper_audit.py leakage <drafted file> --section "<Section>"
   python3 -I -B <skill folder>/scripts/paper_audit.py flow <drafted file>
   ```
   Treat every hit as a candidate to verify and fix before moving to `reverse-outline` or `unslop`.
