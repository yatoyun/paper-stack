# Verify (L1)

Check every number, claim and citation in the manuscript against its source, before anyone relies on them. Report what fails and how to fix it. Do not fix anything silently.

Read first: `principles/scientific-rigor.md`, `references/state-files.md`. A lock is not required.

Before starting, open a phase checklist (`references/hosts.md`): Shipped claims, Mechanical pass, Numbers, Claims, Citations, Cross-refs & blast radius, Matrix & verdict.

## Steps

1. **List the claims as shipped.** List the claims in the exact words of the manuscript, with their locations. When `claims.md` exists, map each claim to its row.
2. **Mechanical pass.** Run from the paper project root:

   ```sh
   python3 -I -B <skill folder>/scripts/paper_audit.py all <manuscript files or folder> \
     --sources <result files> --bib <bib files> --lock .paper-stack/story-lock.md
   python3 -I -B <skill folder>/scripts/paper_audit.py lint-state
   ```

   - Leave out `--lock` when there is no lock. Skip `lint-state` when `.paper-stack/` does not exist.
   - Pass result tables (not raw training logs); use `--by`, `--measure`, `--compare` as needed (`workflows/architect.md`).
   - Treat script output as candidates to verify in context.
3. **Numbers.** Check every number in the text, the tables, the figures and the captions:
   - Trace it to a source cell or line. "Found" is only a lead, so confirm the row, metric, split and setting.
   - For a number marked "not found", find its source, or recompute it (a delta, an average, a relative gain) and check the arithmetic. If neither works, report it as a mismatch.
   - The same quantity has the same value everywhere: the abstract, introduction, results, tables, figures, captions and conclusion. Recommend `paper_audit.py macros` (`numbers.tex`) if drift recurs.
   - Rounding and decimals are consistent, direction words match the metric, and speed/gain numbers obey arithmetic and physical limits ("Test the number" items 9–10).
4. **Claims.** Put every comparative or causal claim through "Test the number" in `principles/scientific-rigor.md`. Record the issue type of each failure.
5. **Citations.**
   - Every key exists.
   - Every cited entry has a DOI, an arXiv ID or a URL, or its source was opened and checked.
   - Entries added during this project were opened before they were added.
   - Where the text says what a cited work showed, check it against that work when it is available. Otherwise, mark the attribution as unverified for the researcher.
6. **Cross-references, captions and blast radius.** Every referenced figure and table exists, and each caption matches its content (for example, the caption and setup give the same seed count). When verifying after a re-run result, a narrowed claim, or a renamed term, trace its blast radius across Abstract, Introduction, Method, Tables, Figures, Captions, Discussion and Conclusion so no stale wording or number survives.
7. **Matrix.** When `claims.md` exists, check it against the manuscript: every assertion maps to a row, and no `untested` or `contradicted` claim appears as an assertion. Change a status, an issue or an allowed wording only where it must change, and list each change in the report. A change to `claims.md` breaks the approved lock's hash, so the next `write` needs a new lock version. Without `claims.md`, list each claim with its verdict in the report instead.

## Verdict

- **Ready:** no mismatch, no unsupported assertion, no open marker, no undefined citation key, and every cited work and attribution verified, or marked by the researcher as checked.
- **Not ready:** list the blockers first.
- **Inconclusive:** a check could not run, for example because result files are missing or sources could not be opened. Name what is missing.

## Output

Write a report in `verify/`, named as `references/state-files.md` describes:

- The verdict.
- Each problem in the findings format, with its location, the sentence as shipped, the evidence and the smallest fix.
- The mechanical report, as an appendix.

The next step is to fix the blockers from the top layer down (`SKILL.md`), then run `review`.
