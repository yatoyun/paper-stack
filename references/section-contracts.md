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

## Per-section contract

| Section | Role | Allowed inputs (`pack-context`) | Negative constraints (Forbidden content) | Max zoom |
|---------|------|---------------------------------|------------------------------------------|----------|
| **Abstract** | Compress problem, limitation, core idea, and headline result into one self-contained arc (broad → narrow → broad) | 1-sentence problem, 1-sentence prior-work limit, 1-sentence core idea, headline numbers (from cited `claims.md` / `evidence.md` rows), `Terms` table | Architecture details, internal module names, loss function decompositions, hyperparameters, step-by-step pipelines, undefined acronyms | `L3` |
| **Introduction** | Sell *Why* (observed problem and root cause) and *What* (insight, conceptual design, contributions, and scope) following `L1 → L2 → L3` | Problem, root cause of prior failures, core Insight, Contributions (max 3), headline scope/result, `Terms`, locked `outline.md` rows for Introduction | *How* (implementation procedures), display equations/formulas, loss breakdowns, module internals, hyperparameters, detailed pipeline walkthroughs, "In this section we..." roadmaps in short conference papers | `L3` |
| **Related Work** | Draw taxonomy axes and structural boundaries between prior paradigms and this work | Prior-work list/notes, explicit comparison/taxonomy axes, 1-sentence structural difference from our approach per axis, `Terms`, locked `outline.md` rows for Related Work | Explaining how our method works (mentions of our approach are restricted to 1–2 contrastive sentences at the end of each subsection); unstructured paper listing (`A did X. B did Y.`) without comparison axes | `L3` |
| **Method** | Sole home for formalization, procedure, and design assumptions | Locked `outline.md` rows for Method, method notes, symbol table, `Terms`, relevant `method` / `mechanism` claims | Repeating long motivational background from Introduction; presenting untested design intent as an established mechanism | `L4` |
| **Experiments / Results** | Answer each thread's question with controlled comparisons, variance, and limiting results | Locked `outline.md` rows, cited `claims.md` / `evidence.md` rows, result tables, `Terms` | Re-explaining Method internals (use at most a one-clause reminder pointing to Sec. X); mixing multiple comparisons in one paragraph | `L4` (setup/metrics only; no method re-spec) |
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
