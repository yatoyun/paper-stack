# Scientific rigor (L1)

What a claim needs before the paper may state it. Full citations are in `references/sources.md`.

## Claims and evidence

Every claim the paper makes has a row in `claims.md`, with a kind, its evidence, a status and, when it is not supported, an issue. `references/state-files.md` defines the columns. The issue values mean:

| Issue | The claim fails because |
|-------|-------------------------|
| `direction` | The evidence points the other way, or the metric is lower-is-better and the wording says "improves". |
| `magnitude` | The wording makes the effect larger than the numbers show. |
| `variance` | The runs do not separate the difference from zero: its interval includes zero (item 3 of "Test the number"), or no spread is reported. |
| `fairness` | The compared methods ran under different conditions or with unequal tuning. |
| `test-hygiene` | Something was selected or tuned on the test set. |
| `attribution` | No ablation isolates the component that gets the credit. |
| `scope` | The wording covers datasets, settings or tasks that were not tested. |
| `causal-language` | "Causes", "because" or "leads to" without an intervention that shows it. |
| `selective-reporting` | Runs, seeds, datasets or metrics were dropped without saying so. |
| `citation` | The cited work does not exist, does not say this, or was never opened. |
| `missing-file` | The evidence may exist, but nobody has seen it here. |

For `variance` and `direction`, narrow or restate the claim. A hedge does not fix them: "may improve" still implies an improvement that the data does not show.

## Test the number before trusting it

This section adapts the idea of a benchmark checklist to experimental claims. Write down the claim exactly as the paper would ship it, then test that sentence:

1. **Same conditions.** Backbone, pretraining, input features, data split, resolution, training budget and test-time tricks match, or the text says where they differ.
2. **Equal tuning.** Baselines received the same tuning effort. Numbers copied from other papers are labeled as such, together with their settings.
3. **Variance.** Report how many seeds or runs, and mean ± standard deviation (or a confidence interval), saying which. Judge a difference by the uncertainty of the difference itself, which depends on how the runs were made:
   - **Paired runs** (the methods share seeds, splits or folds on the same data): use the per-seed differences. Runs on different datasets never pair, whatever their seed numbers. Report their mean with its 95% confidence interval, and in how many seeds the sign held; `paper_audit.py aggregates` prints these, the standard error and an exact sign test. Variation that the seeds share cancels out, so a difference smaller than either method's standard deviation can still be consistent: +1.0 in all six seeds is a clear effect even when each method's standard deviation is 10.
   - **Independent runs:** compare the difference with the standard error of the difference (Welch), not with either method's standard deviation.
   - Paired runs answer two different questions, and each claim uses the test for its own question. Is the average better? That is what "improves accuracy by 1.2 points" says; the interval of the mean difference, or a paired t-test, answers it. Is it better in most runs? That is what "better in 9 of 10 seeds" says; the count of pairs with a sign test answers it. The two can disagree: +1 in 9 pairs and −100 in 1 give a mean of −9.1 whose interval includes zero, while the sign test gives p ≈ 0.02. Then the paper may say that the method was better in 9 of 10 pairs and lost heavily in one, not that it improves the average. `aggregates` marks such a row "same direction: no".
   - A Wilcoxon signed-rank test does not count the pairs that improved. It ranks the differences by size and tests whether they are spread symmetrically around zero. A method that gains in 26 of 50 pairs, and whose 24 losses are each larger than every gain, gets p ≈ 0.005 against it from the Wilcoxon test and p ≈ 0.89 from the sign test. For "better in most runs", use the sign test.
   - For independent runs, use Welch's t-test or the interval of the difference of means.
   - Mixed signs, a mean smaller than the spread, and overlapping intervals do not show that there is no difference. With 100 pairs, 65 higher and 35 lower give a mean of 0.30 against a standard deviation of 0.96, yet the interval 0.11 to 0.49 excludes zero (sign test p ≈ 0.0035).
   - When the interval of the mean difference includes zero, the runs do not show an average difference at this number of runs. Say so, with the number of runs.
   - Few runs limit what can be shown either way. With 5 seeds, a two-sided sign test cannot go below p = 0.0625, even when all 5 agree, and the t interval is wide. State what the runs show, for example "higher in all 5 seeds, +0.56 per seed (95% CI 0.27 to 0.85)", and say "significant" only as item 4 allows.
4. **Significance language.** "Significant" needs a named test, what it compared, and the number of runs. Otherwise state the effect and its spread.
5. **Test hygiene.** No checkpoint, threshold, early stopping point or hyperparameter was chosen on the test set. The text says which split was used for selection.
6. **Attribution.** An ablation isolates each component that gets credit. Architecture changes and recipe changes are separate rows.
7. **Scope.** The wording covers only the datasets, metrics and settings that were tested.
8. **The run matches the text.** Configs and logs match the described setting, such as the backbone, epochs and loss weights.
9. **Arithmetic, limits and direction.** Deltas are computed correctly, and the text says whether they are absolute points or relative percent. "Improves" matches the direction of the metric (EER, FID and error rates are lower-is-better). Check physical and arithmetic limits (pstack `benchmark-checklist`): removing a module that takes 10% of runtime cannot yield a 30% speedup—a result past a limit measured a cache, a bug, or skipped work.
10. **Complete reporting and failure counts.** Every dataset, metric and failed/diverged/NaN run is accounted for, or the omission is explained. Best-of-N seeds are disclosed. For speed or efficiency claims, identify the limiter ("Why not double?") and show end-to-end impact alongside micro-benchmarks ("Does it matter?").

Ask what else the number could be measuring before crediting the method: a tuning difference, a data leak, a lucky seed, a bug that skipped work, a dropped failed run, or a metric that ignores the hard cases.

## Make numbers impossible to drift

When the same number appears in the abstract, the text and a table, a typo in one place goes unnoticed. The structural fix is to generate a `numbers.tex` file from the result files, for example `\newcommand{\aucMain}{84.2}`, and to use the macro everywhere. Generate candidate macros directly with `python3 -I -B <skill folder>/scripts/paper_audit.py macros <results.csv> ...` and recommend it to the researcher; it is their choice.

## Mechanisms and causes

- An explanation of why the method works is a claim of kind `mechanism`. It needs an intervention, such as an ablation or a controlled experiment. Correlational evidence, such as attention maps or feature visualizations, supports "is associated with", not "causes".
- Keep speculation in sentences that say it is speculation (Lipton & Steinhardt 2018).

## Limitations

State the assumptions, what happens when they fail, the limited scope (few datasets or runs), and known failure cases. A limitation that a reviewer finds and the paper did not state costs more than one the paper states (NeurIPS Paper Checklist).

## Reproducibility

The text gives the data splits, the hyperparameters and how they were chosen, the number of seeds, and the compute. Statements about code or data release appear only when the researcher has said they are true.

## Citations

- Every cited work must exist and must say what the text attributes to it. Search snippets, memory and other papers' reference lists are leads, not verification.
- Any mode may add a `.bib` entry, but only after opening the source in this session (its DOI, arXiv or venue page) and taking the authors, title, venue, year and identifier from it. Report every entry you added.
- Never fill in authors, year, venue or title from memory. If the source is not open, write `[CITE: what is needed]`.
- Cite the primary source. Prefer the published version over a preprint when both exist.
- A novelty claim ("the first to") needs the closest prior work, opened and compared. "To our knowledge" still needs a search that the researcher can describe.
- Describe prior work accurately, including its strengths.

## AI use, confidentiality and data

- The researcher is the author and is accountable. AI is not an author.
- Disclosure of AI use follows the venue and the institution, and the rules differ: NeurIPS, for example, asks for a declaration when language models are part of the method, not when they only edited the text. Check the current rules each time. Never invent a disclosure statement or a statement that no AI was used.
- Unpublished work stays within the host running this session and the services that `project.md` allows. What `project.md` lists as confidential stays out of web searches and external tools.
- Manuscripts that the researcher is refereeing are confidential. Do not process them with this skill.
- Check dataset licenses, and the ethics statements the venue requires for data with people in it, such as faces in surveillance video.
