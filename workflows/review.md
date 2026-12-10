# Review (L1 to L4)

Get the review that a fresh reader would write, and check whether the story comes through without the author's notes. Use this mode only on the researcher's own manuscript.

Read first: `references/state-files.md`, `references/section-contracts.md`, `references/hosts.md`. A lock is not required.

Before launching anything, open a phase checklist (`references/hosts.md`): Frame, Fan out, Aggregate, Output.

## Frame

- The review is done when the fresh reader has written a full review and every section has a result. A missing result is a gap, not a pass.
- If the researcher provides the venue's review form, use its fields and scale. Otherwise use the NeurIPS 4-axis scale (**Quality**, **Clarity**, **Significance**, **Originality**, each 1–4) plus Limitations check (`references/sources.md`).

## Fan out

Start the fresh reader and the section readers together. Every in-session worker starts with `Read <skill folder>/references/worker.md before anything else.` and uses a fresh subagent.

- **Fresh reader.** It must see the manuscript and nothing else: not `.paper-stack/`, not this conversation. A worker in the session could still open those files, so run the fresh reader as a judge outside the session (`references/hosts.md`). Write one prompt file with the instructions below and the full text of the manuscript files in reading order, and run the same-host judge command from an empty folder. A compiled PDF goes in only as extracted text. If the command cannot run, use a read-only worker with an empty context that reads only the manuscript files, and write in the report that this reader could have opened other files. It writes a conference-style review:
  - a summary, in its own words and not copied from the abstract, of the central claim, the contributions, and the conditions under which the paper says the claim holds or was not tested;
  - in at most four sentences: the problem the authors observed, why they expected their design to help, what they did, and which comparison shows what and how far the paper can claim it;
  - scores (1–4) and one-line justifications on **Quality**, **Clarity**, **Significance**, and **Originality**;
  - strengths;
  - weaknesses, each with a location, an observation, the evidence or criterion, why it matters, and the requested action;
  - questions to the authors (3–5 actionable questions stating what answer would raise or lower the rating);
  - limitations check (whether assumptions, scope bounds, and failure cases are stated honestly);
  - missing experiments or related work, phrased as questions, never as invented citations;
  - a rating and a confidence;
  - the one change that would most improve the paper.
- **Section readers,** one read-only worker per section (`references/hosts.md`), spawned at once. Each gets the section, the abstract and introduction for context, `references/section-contracts.md`, and the outline rows for the section and `claims.md` when they exist. Each reports `PASS`, `ISSUES` or `BLOCKED`, with findings tagged L1 to L4. Every finding has a location and quoted evidence.
  - For **Abstract**, **Introduction**, and **Related Work**, the section reader MUST also audit against `references/section-contracts.md`: flag any `L4` Method Leakage, broken inter-paragraph Given-New continuity, or Related Work paper-listing (`A did X. B did Y.`) without comparison axes (or verify against the latest `.paper-stack/audits/*.md` report).

## Aggregate

1. Compare the fresh reader's summary with the lock's central claim, contributions, Threads and Scope. Without a lock, compare it with the central claim, the contributions and the limits the manuscript itself states. A reader who cannot say what was observed, why the method follows from it, and which comparison answers the question, did not get the thread. A mismatch in the claim or in its scope means that the story does not come through. That is the top finding, at L2 or L3, whatever else the review says. NeurIPS asks its reviewers for this kind of summary and expects authors to agree with a well-written one, so a real reviewer's summary will show the same mismatch.
2. Merge findings that share a root cause. Keep the tone proportionate: prefer narrowing a claim to demanding new experiments.
3. Order the fixes by layer, L1 first, then L2, then L3 (including Method Leakage, broken Causal Chains, and Related Work listing), then L4, and within each layer by severity. When a section has a higher-layer problem, mark its lower-layer fixes as "after the section is restructured". If this is the second consecutive review where fixes sharing one premise failed the same L1/L2 objection, flag **Attack the premise** and return to `architect` instead of proposing another local patch.

## Output

Write a report in `reviews/`, named as `references/state-files.md` describes, then run `python3 -I -B <skill folder>/scripts/paper_audit.py lint-state` to verify every Finding includes checkable evidence. Include:

- The fresh reader's review (including 4-axis Quality/Clarity/Significance/Originality scores), and how it was kept apart: a judge without tools, a judge in a read-only sandbox, or a worker.
- The comparison of the summary with the lock.
- A table of findings by section, with each section's status.
- The ordered list of fixes.

Next, run the mode that owns the top fix: `architect` or `arena` for L1 and L2, `outline` or `reverse-outline` for L3, `unslop` for L4. When the revision is done, run `reflect`.
