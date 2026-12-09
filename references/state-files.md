# Work files (`.paper-stack/`)

Every workflow keeps its state in `.paper-stack/` at the paper project root, which is the folder that holds the manuscript. This file is the only definition of the format of those files. Create a file when a workflow first needs it. Do not create empty templates.

Rules for every file:

- IDs are stable. Never renumber them. To retire an ID, keep the row and set its status or action to `retired: <reason>`.
- Paths are relative to the paper project root.
- These files hold unpublished research. Send them only where `project.md` allows.
- Name reports `YYYY-MM-DD.md`. For a second run on the same day, use `YYYY-MM-DD-2.md`, and so on.

```text
.paper-stack/
  project.md        profile of the paper and its constraints
  evidence.md       evidence index (E1, E2, ...)
  claims.md         claim-evidence matrix (C1, C2, ...)
  design.md         architect's answers, central-claim candidates and spines
  arena/            brief.md, rubric.md, story-A.md ..., synthesis.md
  interrogation.md  adversarial findings (F1, F2, ...)
  story-lock.md     the story the researcher approved
  outline.md        section and paragraph design (P-intro-1, ...)
  figures/          figure briefs, N candidate layouts/renders, and chosen figure spec
  drafts/           prose from write, only when the researcher keeps it out of the manuscript
  verify/           one report per run
  reviews/          one report per run
  decisions.tsv     append-only decision trail (ts, phase, decision, why, evidence, result)
  lessons.md        project rules learned from revisions
  exemplar-patterns.md  patterns from admired papers, when kept for this paper only
```

## project.md

One line per field. Write `unknown` when the researcher has not said.

```markdown
# Project
- Type: conference paper | journal article | master's thesis | workshop paper
- Venue and format: <venue, page limit, template, anonymity rules>
- Manuscript: <main.tex, sections/*.tex>
- Bibliography: <refs.bib>
- Results: <files or folders that hold the numbers>
- Approver: <the researcher's name or role; only this person approves the lock and confirms the outline>
- External models allowed: no | yes: <which other services or model families may read this project>
- Confidential: <unreleased data, partners, anything that must not leave the machine or appear in a search>
- Notes: <advisor preferences, venue rules, deadlines>
```

"External models allowed" covers services and models beyond the host running the session.

## evidence.md

Index the evidence. Point to the files, and copy only the key numbers, so story candidates can use them without reading the raw results.

```markdown
| ID | What it shows | Key numbers | Source | Conditions | Caveats |
|----|---------------|-------------|--------|------------|---------|
| E1 | G2 beats G1 on AUC | G1 81.2 ± 0.3, G2 82.6 ± 0.4 (n=5) | results/main.csv rows 4-13 | dataset X, test split | none |
| E2 | G3 vs G2 difference | G3 82.7 ± 0.5 (n=5); G3 − G2 per seed +0.1 ± 0.3 (95% CI −0.27 to 0.47), higher in 2 of 5 | results/main.csv rows 14-23 | same as E1 | the interval includes zero |
```

- Key numbers: the values a claim would cite, as mean ± standard deviation with n, computed from the source. Say which spread it is when it is not the sample standard deviation. For a comparison of runs that share seeds, add the mean and standard deviation of the per-seed differences, the 95% confidence interval of their mean, and in how many seeds the sign held.
- Source: where the evidence is: a path (`results/main.csv`, `results/main.csv:12`, `results/main.csv rows 4-13`), a table or figure label, or a bibliography key whose source someone has opened. Separate several with `;`. The lock's hash covers every file this column names, so the approved numbers cannot change silently. A word with a slash or a file extension counts as a path; put a path with spaces in backticks. `paper_audit.py hash` refuses a path that is not a file, such as a typo or a folder, so name files rather than folders. Files in `.paper-stack/` count like any others, except `story-lock.md` and `outline.md`: they record the hashes, so `hash` refuses them as sources. Name result tables and logs, not model checkpoints: the gate reads every named file each time it runs. Paths in other columns are not read.
- Conditions: dataset, split, metric, and anything that limits the comparison.
- Caveats: what the evidence does not show.

## claims.md

The claim-evidence matrix. Write each claim as the authors want to say it. Then grade that wording, and record the wording the paper may actually use.

```markdown
| ID | Claim (as the authors want it) | Kind | Evidence | Status | Issue | Scope | Allowed wording | Action |
|----|--------------------------------|------|----------|--------|-------|-------|-----------------|--------|
| C1 | Generation-wise transfer improves AUC over the teacher. | result | E1 | supported | - | dataset X, 5 seeds | as claimed | - |
| C4 | Performance keeps improving as generations are added. | result | E2 | insufficient | variance | G1-G3 only | AUC improves up to G2; G3 shows no measurable gain. | - |
```

Kind:

- `result`: an empirical finding.
- `method`: what the method is or does.
- `mechanism`: why something works. Without an ablation or an analysis that isolates the cause, it is speculation, and the text must label it as such.
- `novelty`: no prior work does this. It needs the closest prior work, opened and cited.
- `background`: a fact about the field. It needs a citation.
- `scope`: a claim that a result holds beyond the tested setting.

Status, and what the text may say:

| Status | Meaning | The text may |
|--------|---------|--------------|
| `supported` | The evidence shows the claim at the stated scope, with variance where it matters. | State it plainly. |
| `to-confirm` | Evidence probably exists, but nobody has checked it here (file missing, run unclear). | Nothing until the researcher confirms. |
| `insufficient` | Evidence exists but does not carry this wording (a difference the runs do not separate from zero, one dataset, no ablation). | Only the allowed wording. |
| `untested` | No experiment or source addresses it. | Nothing. Future work is allowed. |
| `contradicted` | The evidence points the other way. | Nothing. Reframe or drop. |

Issue, when the status is not `supported`: `direction`, `magnitude`, `variance`, `fairness`, `test-hygiene`, `attribution`, `scope`, `causal-language`, `selective-reporting`, `citation`, `missing-file`. `principles/scientific-rigor.md` defines each one.

Allowed wording: the exact wording the paper may use, decided with the researcher. `as claimed` when the status is `supported`. Empty until decided. For `variance` and `direction` issues, narrow or restate the claim. A hedge does not fix them, because "may improve" still implies an improvement that the data does not show.

Action: the smallest open step, such as a named experiment or a source to open. Prefer narrowing the wording to asking for a new experiment.

## design.md

`architect` writes it, and later modes read it.

- The answers to the seven questions, with E-IDs.
- The central-claim candidates.
- The two spines, each mapped to claim IDs, with what each leaves out.
- The researcher's decision about `arena`. If they skip it, write `arena skipped by the researcher on YYYY-MM-DD: "<their words>"`. The lock's Provenance section copies this line.

## arena/

- `brief.md`: the task every candidate receives. It holds the story-card format, the grounding files, and the list of directions. Candidates read only `brief.md` and the files it lists.
- `rubric.md`: the judging criteria. Candidates never see it.
- `story-A.md`, `story-B.md`, and so on: one story card per candidate.
- `synthesis.md`: the scores, the base, the grafts, and the final story card. The format is in `workflows/arena.md`.

## interrogation.md

Each `interrogate` run is added under a heading with its date, and starts with what it attacked:

```markdown
## 2026-12-04

### Scope
Sections: Introduction
Claims: C1, C2, C4
```

`Sections: all` means the whole story or draft, and `Claims: all` means every claim in `claims.md`. A lock may cover only what the latest run's Scope covers: the run with the latest date, or the last of several on one date. That run needs its own Scope, because an older run's Scope says nothing about it. `paper_audit.py hash` refuses a lock that goes beyond the latest Scope, and a latest run without one. The run's findings follow, in the format below.

## Findings

`interrogation.md`, `reviews/*.md` and `verify/*.md` record problems in this format. IDs continue across runs: F1, F2, and so on.

```markdown
### F3 [L1 · major] Gains may come from the stronger backbone
- Location: claims.md C2; sections/experiments.tex:88
- Observation: "Our method outperforms all baselines." The baselines use ResNet-50 and ours uses ViT-B.
- Evidence: E3 lists ViT-B for ours only (results/main.csv header). No same-backbone comparison exists.
- Why it matters: Contribution 1 depends on C2.
- Requested action: Add a ViT-B baseline row, or narrow C2 to the backbone-matched comparison.
- Found by: experiment adversary
```

- Layer: `L1` research logic, `L2` story, `L3` paragraph design, `L4` sentences.
- Severity: `critical` means the central claim or a contribution falls. `major` means a claim must change or a new result is needed. `minor` is a local fix.
- Evidence must point at something checkable: an E-ID and what it shows, a `path:line`, a number with its source, or the missing premise written out as one sentence. A finding without checkable evidence is not a finding. List it under "Dropped", or ask it as a question for the researcher.

## story-lock.md

The contract between the story design and the writing. The agent drafts it with `status: proposed`.

```markdown
# Story lock
status: proposed
version: 1
approved: -
hash: -

## Central claim
<one sentence>

## Reader
<who reads it and what they already know>

## Scope
Sections: all
Claims: all

## Spine
| Step | Content | Claims |
|------|---------|--------|
| Context | ... | C7 |
| Gap | ... | C8 |
| Insight | ... | C5 |
| Approach | ... | C6 |
| Evidence | ... | C1, C2 |
| Implication | ... | C9 |

## Threads
| Thread | Kind | Observation | Rationale and question | Solution | Test |
|--------|------|-------------|------------------------|----------|------|
| T1 | effect | ... (E2) | ... (C5) | ... (C6) | Prediction: ... Control: ..., which keeps ... the same. Shows: ... Does not show: ... (E4, E5) |

## Contributions
1. <contribution> (C1, C2), shown in <planned results subsection>

## Figure 1
<what it shows and the one message it carries>

## Terms
| Use | Avoid |
|-----|-------|
| generation-wise knowledge transfer | iterative self-training; multi-step distillation |

## Dropped or narrowed
| Claim | Decision | Reason |
|-------|----------|--------|

## Accepted risks
| Finding | Researcher's decision |
|---------|-----------------------|

## Provenance
<base story and grafts from arena/synthesis.md, the arena line from design.md, or "minimal lock">
```

**Threads.** One thread, or two connected ones (`principles/storytelling.md`, "Threads"). Each cell names its evidence or claim IDs. Kind is `effect` when the paper claims what the method does, and `mechanism` when it also claims why. In an effect thread, the rationale is design intent (a `method` claim), and the text never states it as a measured cause. In a mechanism thread, the rationale is a `mechanism` claim, and the Test names the competing explanation that the result rules out; without one, the text gives the explanation as a hypothesis. The Test gives the prediction, the control and what it keeps the same, what the result shows, and what it does not show. For example: "Prediction: the module fed estimated depth beats the same module fed random depth on crowded scenes. Control: random depth, which keeps the module and its extra input channel the same. Shows: the gain depends on the depth values. Does not show: that occlusion errors fell." A second thread says in its Observation cell how it connects to the first. The spine's Gap, Insight, Approach and Evidence rows summarize the threads, and every contribution belongs to one of them.

**Scope.** The lock covers what the latest `interrogate` run attacked, as its Scope in `interrogation.md` says. `Sections: all` and `Claims: all` only when that run attacked the whole story. Otherwise, list the sections as the outline will head them (`Sections: Introduction`) and the claim IDs that the run attacked (`Claims: C1, C2, C4`). `paper_audit.py hash` refuses a lock that goes beyond the latest run's Scope, and the gate stops `outline` and `write` from going beyond the lock's. The Scope is part of the body, so changing it needs a new version.

**Proposing.** Finish `claims.md` and `evidence.md` first: the hash covers the lock's body, both files, and every file that `evidence.md` names, because `write` takes its wording and numbers from them. The hash's value starts with one hash over all of them, followed by a short hash per file in brackets, so the gate can name the file that changed. When the lock text is final for this version, run `python3 -I -B <skill folder>/scripts/paper_audit.py hash .paper-stack/story-lock.md` and set `hash:` to its output. Then show the approver the lock with its version and hash, and ask in plain text, not as a multiple-choice option: "Approve version N as written?".

**Approval.** Only the approver named in `project.md` approves, by an explicit yes that names this version, typed in the conversation: for example "Approve v2" or "v2 で確定". The gate checks that the recorded words name the version and no other, so a bare "yes" or "approved" is not enough: ask them to answer with the version. Praise ("looks good"), silence, or approval of another version is not approval. A yes with conditions ("Approve v2, but narrow C4") is a change request: make the change as version N+1, record its hash, and ask again. When an unconditional yes comes:

1. Set `status: approved`.
2. Set `approved:` to the date, the version and the approver's exact words: `approved: 2026-12-04, v2, "Approve v2."` The quotes may also be “ ” or 「 」.
3. Do not run `hash` again. The hash recorded at proposal is what the approver approved.

**Changes.** Any change below the header (the central claim, the scope, the spine, the contributions, the terms, anything), any change to `claims.md` or `evidence.md`, and any change to a file `evidence.md` names, makes the recorded hash stop matching, and the gate fails. That includes a status that `verify` updates and an experiment that was run again. Make a new version: set `status: proposed`, increase `version` by 1, reset `approved: -`, record the new hash, say what changed, and ask again. Outlines and prose made for an older version are stale.

`scripts/paper_audit.py terms` reads the Terms table: the first column is the term to use, and the second lists the variants to avoid, separated by `;`. Names of other works' methods are not variants. Do not list them.

## outline.md

```markdown
# Outline
lock_version: 1
status: draft
confirmed: -
hash: -

## Sections
| Section | Context | Content | Conclusion | Claims | Figures and tables | Budget |
|---------|---------|---------|------------|--------|--------------------|--------|

## Paragraphs: Introduction
| ID | Role | Reader should understand | Given | New | Claims and evidence | Ends with | Next |
|----|------|--------------------------|-------|-----|---------------------|-----------|------|
| P-intro-1 | Background | Why WSVAD matters | - | Anomaly detection without frame labels | C7 | Frame labels are costly | P-intro-2 |
```

- `lock_version` is the lock's `version` when the outline was made. Never change it by hand. A new lock version needs a new outline run.
- Given is what earlier paragraphs have already told the reader. New is what this paragraph adds. Ends with is the point at the end of the paragraph, where the next paragraph picks it up.
- **Presenting.** When the outline is ready, set `hash:` to the output of `paper_audit.py hash .paper-stack/outline.md`, and ask the approver in plain text to confirm the outline for lock version N. The hash covers the outline's body and the hash of the lock it was made for, so a confirmed outline does not carry over to another lock, even one with the same version number.
- **Confirmation.** The approver named in `project.md` confirms the outline as a whole, typed in the conversation, with words that name the lock version, as in "Outline for v2 confirmed" or "v2 のアウトラインで確定". Then set `status: confirmed` and set `confirmed:` to the date, the lock version and their words: `confirmed: 2026-12-04, v2, "Outline for v2 confirmed."` Do not run `hash` again. A yes with conditions is a change request: edit, record the new hash, and ask again.
- Each section to be written has a `## Paragraphs: <Section>` table. `write` names that section to the gate.
- Any later change below the header breaks the hash. Set `status: draft`, reset `confirmed: -`, record the new hash, and ask again.

## lessons.md

Project rules learned from revisions. `workflows/reflect.md` adds rows after the researcher approves them. Every mode reads this file at the start. Drop a rule once a structural check or script makes the mistake impossible.

```markdown
| Rule | Enforced by | Since | Evidence |
|------|-------------|-------|----------|
| Do not write "significantly" without a named test. | paper_audit.py flags U3, verify step 4 | 2026-12-04 | advisor comment on draft 2 |
```

## decisions.tsv

Append-only decision trail inspired by pstack's `show-me-your-work`. Record decision points (lock approvals, claim downgrades, dropped baselines, figure picks, pivots)—not routine edits. Append via:

```sh
python3 -I -B <skill folder>/scripts/log_decision.py log \
  --phase interrogate --decision "Narrowed C4 to G1-G2" \
  --why "G3-G2 95% CI includes zero" --evidence "claims.md C4; E2" --result narrowed
```

Columns are tab-separated, single-line: `ts`, `phase`, `decision`, `why`, `evidence`, `result`. Never edit or delete past rows; record a superseding row instead. Validate with `log_decision.py check`.

## figures/

Working folder for `workflows/figure.md`, organized per figure slug (e.g. `.paper-stack/figures/fig1-overview/`):

- `brief.md`: the locked message, grounded components/numbers, target venue style, and anti-clutter constraints.
- `candidates/`: `01_*` through `10_*` (or `N`), each with a distinct visual architecture, rendered preview (SVG/PNG/PDF), and a one-line caption/rationale.
- `selection.md`: the researcher's pick, requested refinements, and final placement/caption check.
