# Interrogate (L1, L2)

Adversaries try to break the story or a draft. A finding survives only when it is anchored to checkable evidence. Report the findings without fixing them. Then turn the researcher's decisions into a proposed story lock.

Read first: `principles/scientific-rigor.md`, `references/state-files.md`, `references/hosts.md`.

Before launching anything, open a phase checklist (`references/hosts.md`): Frame, Fan out, Verify, Output, Propose lock.

## Frame

1. **Inputs.** Interrogate needs `evidence.md` and `claims.md`. If they do not exist, run `architect` first.
2. **Scope.** By default, the synthesized card in `arena/synthesis.md`, or the story the researcher chose as recorded in `design.md`. When the researcher names a draft or a section, use that instead.
3. **Intent.** Restate the intent in your own words in one paragraph: what the paper claims, for which reader, and on which evidence. Ask the researcher if the intent is unclear.
4. **Attack the premise.** If two or more prior interrogation or review rounds failed on findings sharing one underlying premise, stop proposing local patches: write the premise down in one sentence and test it directly against `evidence.md` before running another lock version.

## Fan out

Spawn four fresh read-only adversaries at once (`references/hosts.md`), starting each brief with `Read <skill folder>/references/worker.md before anything else.` When `project.md` allows external models and the model settings file lists `interrogate adversaries`, spread the four seats across distinct model families; otherwise run on the session model and say so. Give each the scope, the intent and its role:

- **Novelty.** Is the delta over the closest prior work real and correctly described?
  - Name prior work only from sources in the project or opened in this session.
  - When you suspect prior work you have not seen, write a question with a search query, never an invented citation.
- **Experiments.** Fairness, equal tuning, seeds and spread, test hygiene, an ablation for every credited component, dataset coverage, and the choice of metric ("Test the number" in `principles/scientific-rigor.md`).
- **Logic.** Leaps between claims, missing premises, causal or mechanism language without an intervention, other explanations for the gain, and wording wider than the evidence. Check the threads ("Threads" in `principles/storytelling.md`): an observation not shown on data; a question that no comparison answers, or a comparison presented as answering a different question; a mechanism claimed without a test that rules out a competing explanation; a solution that does not follow from its rationale; a third thread; or a contribution outside every thread.
- **Reader.** A researcher outside the subfield reads the card or the draft. Where do they get lost? Can they state the problem, why it is hard, and the insight?

Every adversary gets this brief:

> Break this story. For each finding, give:
> - a title;
> - the claim ID or the exact sentence you attack;
> - the evidence that breaks it: an E-ID with what it shows, a file and line, a number with its source, or the missing premise written out as one sentence;
> - which claim or contribution falls if the finding holds;
> - the smallest fix: narrow, hedge, add a named experiment, reframe, or cite.
>
> Leave out style and taste. Leave out anything you cannot anchor. No findings is a valid result.

## Verify

Check the evidence of each finding yourself against the files.

- Keep a finding when its evidence holds and the failure breaks something the story needs.
- Merge findings that share a root cause.
- Drop the rest, with a one-line reason each.
- Keep every verified finding. Adversaries find different failures, so no single adversary's list wins.

## Output

Add this run to `interrogation.md` under a heading with today's date, in the format of `references/state-files.md`. Start with `### Scope`: `Sections:` the sections or parts of the story this run attacked, and `Claims:` the claim IDs it attacked. Write `all` only for the whole story and for every claim in `claims.md`. Every run needs its own Scope: `hash` reads the latest run's and never falls back to an older one. Then add these sections:

- **Intent:** the restatement.
- **Findings:** most severe first. Each has its layer, severity, location, observation, evidence, why it matters, requested action, and the adversaries that found it.
- **Dropped:** for each adversary, the count of dropped findings and the reasons.
- **Questions for the researcher:** facts only they can supply, such as whether a baseline was tuned or which split selected the checkpoint.

Do not apply fixes.

## Propose the lock

1. Ask the researcher to decide each `critical` and `major` finding: fix it now (narrow the claim, or run the experiment), or accept the risk. Frame each item with options, gain/cost and your pick so the researcher can decide from the reply alone.
2. Apply the decisions to `claims.md` first. Write the decided text in the Allowed wording column. Finish `claims.md` and `evidence.md` before the next step, because the lock's hash covers them.
3. Draft `story-lock.md` with `status: proposed` and the next version number. Fill in the central claim, the reader, the scope, the spine, the contributions, Figure 1, the terms, the dropped or narrowed claims, the accepted risks and the provenance. The scope is this run's Scope: when the run attacked only the Introduction, the lock covers only the Introduction and its claims. Run `python3 -I -B <skill folder>/scripts/paper_audit.py lint-state --strict` to verify no unconfirmed/untested/contradicted claims leak into the lock and no finding lacks evidence. When clean, record the lock hash ("Proposing" in `references/state-files.md`). `hash` refuses a lock whose Scope goes beyond this run's.
4. Show the approver the lock with its version and hash, and the open risks, and ask in plain text whether they approve this version. Ask them to name the version in their answer. Record the approval only as "Approval" in `references/state-files.md` describes, then log the approval and any claim downgrades via `scripts/log_decision.py`. After approval, the next mode is `outline`.

## Minimal lock

When the researcher wants to write a section soon, make a smaller lock instead of skipping the gate:

1. Record their request in `design.md` as the arena line: `arena skipped by the researcher on YYYY-MM-DD: "<their words>"`.
2. Run `architect` only for the claims the section needs: their rows in `evidence.md` and `claims.md`.
3. Run two adversaries, experiments and logic, on those claims, and verify their findings as above. Record the run in `interrogation.md` as in Output, with the section and those claims as its Scope.
4. Draft a lock with the central claim, the contributions, the terms, and a Dropped or narrowed section for the claims the section uses. Its Scope is the run's Scope: `Sections: Introduction` and `Claims: C1, C2, C4`. Write `minimal lock` in its Provenance section.
5. Propose it and ask for approval as in "Propose the lock".

The gate keeps `outline` and `write` inside the Scope. Writing another section, or using another claim, needs a new lock version that covers it. A later full `arena` or `interrogate` that changes the story also produces a new version, as usual.
