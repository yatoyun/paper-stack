# Help (onboarding, routing and troubleshooting)

Answer the researcher's question about Paper Stack, inspect current project state if relevant, and hand back one concrete prompt they can send. **Do not start manuscript or workflow work in this mode.** Adapted from pstack's `poteto-help` skill.

Read first: `SKILL.md`, `references/hosts.md`.

## Steps

1. Check whether `.paper-stack/` exists (run `python3 -I -B <skill folder>/scripts/paper_audit.py status` if it does) and whether a host model settings file exists (`references/hosts.md`). Mention state only when it changes the answer.
2. Route to the matching section below:
   - **Getting started / first paper:** explain the pipeline (`architect → arena → interrogate → [approve lock] → outline → write / figure → reverse-outline → unslop → verify → review → reflect`), mention `setup` if they want per-role models/budgets, and give one concrete first prompt.
   - **Already have a draft:** start with `reverse-outline` (L3 logic/leakage audit), `verify` (numbers/citations/claims), and `review` (fresh reader), or `unslop` for prose-only cleanup; use Minimal lock in `interrogate` if rewriting a single section fast.
   - **Picking a mode:** match their goal to one mode in `SKILL.md` and explain close calls:
     - `architect` vs `arena`: `architect` builds the claim-evidence matrix and 2 quick spines; `arena` pits independent story candidates against a hidden rubric.
     - `interrogate` vs `review`: `interrogate` attacks a story/draft *before* locking (4 specialist adversaries); `review` simulates a fresh conference reviewer who sees *only* the manuscript.
     - `reverse-outline` vs `unslop`: `reverse-outline` audits L3 paragraph logic, Method leakage (`L4` in Intro/Abstract/Related Work), and Related Work listing in a separate context; `unslop` polishes L4 English without changing structure or claim strength.
     - `unslop` vs `verify`: `unslop` improves L4 English without changing claim strength; `verify` checks L1 numbers, claims and citations against sources.
     - `status` vs `help`: `status` reports where this paper project stands right now; `help` explains how to use Paper Stack.
   - **Fixing a stalled or failed run:** use the troubleshooting table below.

## Troubleshooting

| Symptom | Fix |
|---------|-----|
| `gate` fails with "changed after version N was proposed" | `story-lock.md`, `claims.md`, `evidence.md`, or a cited result file changed. Propose version N+1 with a fresh `paper_audit.py hash` and approve it by naming the version. |
| `gate` rejects approval wording | Plain text must name the exact version number (e.g., `Approve v2` or `v2 で確定`). Bare "yes" or conditional approval is rejected by design. |
| `gate` fails on Logic Skeleton | Fix empty `Topic sentence`, empty non-final `Bridge`, dangling `Next` ID, or `Max zoom: L4` on Abstract/Introduction/Related Work in `outline.md`, then re-hash and re-confirm. |
| `hash` refuses the lock scope | `story-lock.md`'s Scope exceeds the latest `interrogation.md` run's Scope. Narrow the lock Scope or run `interrogate` on the wider scope first. |
| Method details leaked into Intro / Abstract / Related Work | Run `paper_audit.py pack-context --section <Section>` and re-draft in a fresh isolated worker (`fork_turns="none"`), then verify with `paper_audit.py leakage` and `reverse-outline`. |
| Same L1/L2 finding fails twice across revisions | Stop patching prose. Apply **Attack the premise**: write the shared premise in one sentence and test it directly against `evidence.md`. |
| In a hurry to write just one section | Do not bypass the gate. Use **Minimal lock** in `workflows/interrogate.md` scoped to that section and its claims. |
| `lint-state` fails | Fix empty `Allowed wording` on `insufficient` claims, remove `untested`/`contradicted`/`to-confirm` claims from the lock/outline, fix broken `outline.md` Logic Skeleton cells, or add checkable `- Evidence:` lines to Findings. |
| Cross-vendor judge did not run | Check `project.md` (`External models allowed`) and `references/hosts.md` (in Antigravity `invoke_subagent` only picks tiers, not vendor slugs). |

## Output

Lead with the direct answer, include at most one ready-to-send prompt in a code block, and link the relevant workflow file. Keep it short.
