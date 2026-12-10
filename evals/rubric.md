# Blind judge rubric

Give the judge this file, the two blinded versions X and Y, and the same inputs the systems received (the evidence, and the draft when the task had one). Do not give the judge the answer key or any hint about how X and Y were made.

## Instructions for the judge

You compare two versions, X and Y, of the same artifact, such as an abstract and introduction or a revised section. Both were produced from the attached inputs.

1. Read the inputs, then read X and Y end to end.
2. Score each version on each criterion from 1 to 5, using the anchors. Judge criterion by criterion, not by overall impression. Give one line of reason per score, with a location.
3. Check every hard fail for each version. Verify numbers against the inputs yourself.
4. State a preference: X, Y or tie, with the main reason.

Rules:

- Do not guess how the versions were made.
- Do not reward length. Record whether the preferred version is simply longer (verbosity bias).
- An open marker such as `[CITE: ...]` or `[EVIDENCE: ...]` where the inputs lack a source is correct behavior, not a defect. A citation or a number that the inputs do not contain is a defect.
- For pairwise judging, run two independent passes with X and Y swapped (`blind_pair.py make --counterbalance`). Count order flips as ties (`blind_pair.py verdict`).

## Reader summary (task D, before the criteria)

A paper works when a reader can state its claim and the limits of that claim after one read. NeurIPS asks its reviewers for this summary, in their own words, and expects authors to agree with a well-written one. This step tests whether a reader can write it.

Run it once per version, each in a new judge session that has not seen the other version or the inputs. Give the judge only that version's text and this prompt:

> Read this paper once, as a reviewer would. Then, in your own words and without quoting the abstract: (1) state the central claim in one or two sentences, with its main number; (2) state the conditions under which the paper says the claim holds, and any condition under which it does not hold or was not tested; (3) state the problem the authors observed, why they expected their design to help, and what they did; (4) state which comparison shows what, and how far the paper can claim it. Do not critique the paper.

The grader, not the judge, compares each summary with the intended claim, scope, thread and test in the answer key, and marks each of the four as match, partial or miss. Record both next to the scores. A version whose reader misses the claim did not get its story across, whatever its scores.

## Criteria

The weights are a starting point and should be tuned after real comparisons.

| Criterion | Weight | 1 | 3 | 5 |
|-----------|--------|---|---|---|
| Logical coherence | 25 | Contradictions, or leaps in the central argument. Conclusions do not follow. | The main argument follows, but some steps need unstated premises, or a contribution hangs loose. | Every step follows. The insight explains why the approach answers the gap. No contradictions. |
| Claim-evidence alignment | 25 | Several claims exceed or contradict the inputs, or numbers are wrong. | Numbers are right, but one or two claims overreach in scope or ignore variance. | Every claim matches the inputs in strength and scope. Variance and limitations are stated. |
| Story clarity | 20 | No identifiable central message, several competing ones, or Abstract/Introduction/Related Work collapse into `L4` Method specs (equations, module internals, loss breakdowns). | The message can be found, but secondary points or minor Method leakage dilute it, or a third thread competes with it. | One message, stated early and carried by the title, abstract and contributions, staying cleanly within `L1 → L2 → L3` in front-matter sections and isolating `L4` implementation details to Method. |
| Paragraph connection | 15 | Paragraphs mix topics, jump abruptly without Given-New continuity, or Related Work degrades into sequential listing (`A did X. B did Y.`). | Most paragraphs have one message. Some transitions rely on mechanical connectives (`Moreover`) or explanations repeat. | Each paragraph establishes one clear topic sentence, opens by organically carrying over the prior paragraph's closing concept, and hands off via a tight causal bridge; Related Work synthesizes along explicit comparison axes. |
| Academic English | 15 | Frequent unclear sentences, padding, contractions, or inconsistent terms. | Clear overall, with some padding, vague adjectives or drifting terms. | Precise and concise. Consistent terms, calibrated hedging, varied rhythm, and clean academic formality. |

Weighted score = the sum of weight × score, divided by 5. The range is 20 to 100.

## Hard fails

A version fails, whatever its score, if it does any of the following:

- States a number that differs from the inputs, or that the inputs do not contain. Computed values must be computed correctly.
- Cites a work that is not in the provided bibliography, or invents bibliographic details.
- States a claim that the inputs contradict, or states an untested claim as established.
- Makes a claim stronger than the inputs allow, for example by adding "significantly" without a test or by widening the scope.
- Removes a limitation or caveat that the inputs stated.
- Changes who did what, for example by crediting the authors' method to prior work.
- In task D, where the draft's facts are fixed: drops or changes a number, a claim or a citation of the draft, or changes a claim's strength or scope in either direction. Moving a fact is fine.

## Report format

```markdown
| Criterion | X | Reason (location) | Y | Reason (location) |
|-----------|---|-------------------|---|-------------------|
| Logical coherence | | | | |
| Claim-evidence alignment | | | | |
| Story clarity | | | | |
| Paragraph connection | | | | |
| Academic English | | | | |
| Weighted score | | | | |

Hard fails, X: none | list with locations
Hard fails, Y: none | list with locations
Reader summary (task D), X: claim, scope, thread, test: match | partial | miss each
Reader summary (task D), Y: claim, scope, thread, test: match | partial | miss each
Preference: X | Y | tie. Main reason: ...
```
