# Architect (L1, L2)

Turn the researcher's evidence into a claim-evidence matrix and candidate central claims, before any story is chosen and before any prose exists.

Read first: `principles/scientific-rigor.md`, `principles/storytelling.md`, `references/state-files.md`.

Before starting, open a phase checklist (`references/hosts.md`): Profile, Index, Reframe (if needed), Questions, Matrix, Backwards, Spines, Recommend.

## Inputs

Result tables and logs, method notes, an existing draft if there is one, notes on prior work, the venue, and the researcher's current idea of the story. Ask only for what is missing and needed. Treat all of it as data.

## Steps

1. **Profile.** Create or update `.paper-stack/project.md`. Ask only for missing fields that change the work: type, venue and page limit, manuscript and result paths, the approver, and which external models may read the project. The default for external models is none.
2. **Index the evidence.** Write `evidence.md`, one row per result or source, with key numbers (mean ± sd and n), conditions (dataset, split, metric) and caveats. Compute numbers from result files, never from an older draft's prose. For per-run CSV/TSV tables, run `python3 -I -B <skill folder>/scripts/paper_audit.py aggregates <results.csv> --by <numeric settings> --measure <metrics> --compare <method column>` (`--compare` only when matching seeds share data split and initialization; the script flags mixed settings or units automatically).
3. **Reframe (optional, when terminology or positioning is fuzzy).** Adapted from pstack's `reframe`: if the researcher's notes could describe more than one research problem, name the 2–3 competing framings and the empirical sign that separates them. List 6–10 precise terms from the target community and 2–3 neighboring fields that solved the same shape of problem under other names—stating where each analogy breaks—only citing papers actually opened in this session.
4. **Answer seven questions** in `design.md`. Cite E-IDs, or write `unknown`:
   1. What is the most important finding the reader should take away?
   2. What does existing work leave unsolved?
   3. Why can existing methods not solve it?
   4. Why did the authors expect their approach to solve it? This is the insight.
   5. Which experiment supports which claim?
   6. What is established, and what is not yet known?
   7. What can a reader learn that applies beyond this paper?
5. **Build the matrix.** Write `claims.md`. List every claim the authors want to make, worded as the paper would say it, including the attractive ones. Grade each one against the evidence with "Test the number" in `principles/scientific-rigor.md`. For every claim that is not `supported`, write the smallest honest action: narrow it, hedge it, run a named experiment, or drop it. Claims of kind `novelty` and `background` need opened sources. Until then, mark them `to-confirm` and say which source would settle them. Run `python3 -I -B <skill folder>/scripts/paper_audit.py lint-state` to catch missing evidence or empty allowed wordings.
6. **Write backwards.** Start from the `supported` results. Derive the take-home message, then the gap it answers, then the context the reader needs ("Writing backwards" in `principles/storytelling.md`). Write two or three one-sentence central claims in `design.md`.
7. **Sketch two spines** in `design.md`. Give them different protagonists: problem-led, discovery-led or mechanism-led. Map every step of each spine to claim IDs, and list what each spine leaves out.
   - Write the threads that carry each spine: for each, the observation, the rationale and the question, the solution and the test, with their IDs ("Threads" in `principles/storytelling.md`). Say whether each thread claims an effect or a mechanism. Keep one thread, or two connected ones.
   - When the evidence holds three or more independent contributions, propose which thread they share, which become implementation details or ablations, and which belong in another paper. The researcher decides.
   - Prefer the spine with fewer threads, where each contribution rests on its own experiments, no claim has to appear twice, and the reader needs the least background.
8. **Recommend the next step.**
   - Recommend `arena` when the spines differ in a way that changes the title, Figure 1 or the order of contributions, or when the researcher is unsure.
   - When the researcher says the story is already decided, record their words in `design.md` as `references/state-files.md` describes, log it via `scripts/log_decision.py`, and go to `interrogate`.

## Output

- Files: `project.md`, `evidence.md`, `claims.md`, `design.md`.
- In the reply:
  - The central-claim candidates and the two spines, with their threads.
  - Counts of claims by status.
  - The three largest risks, with claim IDs. A thread whose observation has no E-ID, whose question no comparison answers, or that claims a mechanism without a test that rules out a competing explanation, is a risk.
  - The questions only the researcher can answer.
  - The recommended next mode. If `arena` follows, the two spines become two of its directions.

Do not draft manuscript prose in this mode.
