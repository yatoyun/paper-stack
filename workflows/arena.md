# Arena (L2)

Make independent story candidates from the same evidence, judge them on a fixed rubric, pick a base, and graft the best parts of the others into it. A single attempt tends to defend its first framing. Competing candidates expose better ones.

Read first: `principles/storytelling.md`, `references/state-files.md`, `references/hosts.md`.

Before launching anything, open a list with one entry per phase: Frame, Fan out, Judge, Pick, Graft, Verify.

## Frame

1. **Grounding.** Candidates read only `project.md`, `evidence.md` and `claims.md`, plus any notes the researcher names. If `claims.md` does not exist, run `architect` first.
2. **Directions.** Choose three directions with different protagonists. The default is problem-led, discovery-led and mechanism-led (`principles/storytelling.md`).
   - Adapt the directions to the research. Use the spines in `design.md` as directions.
   - Add a fourth direction only when the researcher asks for it.
   - Each direction is a premise to test, not a fact.
3. **Brief.** Write `arena/brief.md`: the task, the direction for each candidate, the grounding files, and the story card format below. Every candidate gets the same brief except for its direction, so the brief is the contract.
4. **Rubric.** Write `arena/rubric.md` before the fan-out. Candidates never see it. In the sequential protocol, one context writes everything, so write the rubric after every card is saved instead. Score each criterion from 1 to 5, and write anchors for scores 1, 3 and 5 that are specific to this paper. The default criteria:
   - **Novelty:** the delta over the closest prior work is explicit, and the evidence and opened sources back it.
   - **Logical necessity:** each step of the spine follows from the previous one, and the insight makes the approach the natural answer to the gap. The story runs on one thread, or two connected ones, from an observation through a design rationale and a question to the solution and the comparison that answers it. A third thread, a contribution outside every thread, or a mechanism claimed without a test that rules out a competing explanation lowers the score.
   - **Experimental support:** count the spine claims whose status is not `supported`. Each one lowers the score.
   - **Reader comprehension:** the message fits in one sentence for a researcher outside the subfield, and little background is needed.
   - **Robustness to review:** the strongest attack on the story, and whether `claims.md` can answer it.

Each candidate writes one story card with these parts:

- Title idea
- Central message, in one sentence
- Protagonist
- Spine: context, gap, insight, approach, evidence and implication, each with claim IDs
- Threads, one or two: for each, the observation, the rationale and the question, the solution, and the test (the prediction, the control and what it keeps the same, and how far the result goes), with evidence and claim IDs
- Contributions, each with claim IDs, in the order the results will show them
- Figure 1: what it shows and its one message
- An abstract draft of at most 200 words, using only numbers from `evidence.md`
- What the story leaves out or downplays
- The strongest reviewer attack, and the answer the evidence allows
- Alternatives the candidate considered and rejected, and why
- The claims the story needs that are not `supported`

## Fan out

Spawn one fresh worker per direction, all at once (`references/hosts.md`), starting each brief with `Read <skill folder>/references/worker.md before anything else.` Use the `arena runners` line of the model settings file when configured (subject to `project.md`'s `External models allowed`). Each worker writes `arena/story-<letter>.md`.

- A worker adds no fact that is missing from the grounding files. A missing fact becomes a marker such as `[EVIDENCE: ...]`.
- When no subagents are available, follow the sequential protocol in `references/hosts.md`.
- If a worker produces nothing, continue with the rest and note the dropout.

## Judge

When `project.md` allows a model from another family, give it the rubric and the cards under neutral labels. Ask for a score per criterion with a one-line reason, and a recommended base (`references/hosts.md`). Otherwise, use a fresh judge from the same host: a new worker, or, without subagents, a new run of the host's own command line with the same prompt file (`references/hosts.md`). If neither is possible, score alone. Say which judge ran.

## Pick

Read every card end to end before scoring. Score each card criterion by criterion, not by overall feel, and compare the scores with the judge's.

- Agreement on the base confirms the pick.
- Disagreement means one side is biased or a criterion is ambiguous. Read both sets of reasons. If a criterion was ambiguous, fix its wording before deciding.

Pick the base that the evidence carries best, not the most exciting one. When two cards tie, prefer the one with fewer claims that are not `supported`.

## Graft

Read each losing card once more for what the base should take. That is usually one or two elements per card, such as a sharper statement of the gap or a better Figure 1. Rewrite each graft in the base's own terms, so the story stays one argument. A graft joins one of the base's threads; one that would start a third thread is left out and noted for the researcher. Never average two stories.

- If the cards converge on one shape, note it as strong agreement. No graft is needed.
- If they diverge wildly, the evidence or the frame was under-specified. Return to `architect` and settle which result is central, rather than merging the cards.

## Verify

Check the synthesized card against `claims.md`:

- Every spine claim is `supported` or explicitly narrowed.
- The card has one or two threads, and every contribution belongs to one of them.
- Every number appears in `evidence.md`.
- The grafts introduced nothing new.

A problem found here means one of two things. Either the frame was wrong, so re-frame and re-run, or a candidate had the fix and the graft missed it, so go back to Graft.

## Output

Write `arena/synthesis.md` with:

- The score table, and the judge's verdict or a note that the judge was skipped.
- The base and why it was picked.
- Each graft with its source card.
- What was rejected, and why.
- Convergence and dropouts.
- The verification result.
- The synthesized story card.

In the reply, give the base, the main trade-off against the runner-up, and the decisions that belong to the researcher. The next mode is `interrogate`.
