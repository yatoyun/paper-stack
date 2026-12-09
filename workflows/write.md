# Write (L4)

Draft prose for sections of a confirmed outline, one paragraph at a time, at the strength the evidence allows.

Read first: `principles/academic-writing.md`, `principles/reader-load.md`, `references/state-files.md`, `references/rewrite-examples.md`. If `references/exemplar-patterns.md` or `.paper-stack/exemplar-patterns.md` exists, read it too.

## Gate

Run `python3 -I -B <skill folder>/scripts/paper_audit.py gate --section "<Section>"` from the paper project root, with the section named as in its `## Paragraphs: <Section>` heading in the outline. It checks that the lock is approved and unchanged together with `claims.md`, `evidence.md` and the files `evidence.md` names, that the outline is confirmed for this lock, and that the section and its claims are within the lock's scope. If it fails, stop, report its reasons, and name the mode that fixes them.

## Steps

1. Read the outline rows for the target section, the Terms table in `story-lock.md`, the rows of `claims.md` they cite, and those claims' rows in `evidence.md`.
2. For each paragraph:
   1. Open with a sentence that makes the paragraph's role clear, as its row in the outline sets it ("Paragraphs" in `principles/academic-writing.md`). A results paragraph says what is compared, under which setting, and where it is shown. A method paragraph names the component or the object it works on. An introduction paragraph starts from context the reader shares.
   2. Order the content from Given to New. Start sentences with what the reader already holds and end them with what is new.
   3. Word each claim by its row in `claims.md`: as claimed when `supported`, otherwise its Allowed wording. If the Allowed wording is empty, write `[EVIDENCE: decided wording for C<n>]` and report it. Keep design, observation and explanation apart: say what was changed and what was measured, against what, and mark an explanation that no analysis isolates ("Design, observation and explanation" in `principles/academic-writing.md`). Take every number from the evidence file the claim cites, never from memory or an older draft. Cite only keys that exist in the `.bib`, or add an entry as "Citations" in `principles/scientific-rigor.md` allows. Otherwise write `[CITE: ...]`.
   4. End with what the role calls for: for a result, the difference and how far it holds; for a method, what the step assumes or the marked reason for a design choice; for an introduction paragraph, the gap or the way this paper fills it. The next paragraph picks up from there.
   5. One comparison per results paragraph. A result that limits the claim goes right after the result it limits, not only into the limitations (`principles/storytelling.md`, "Results that limit the claim").
3. After the section, compare it with its outline rows. Each paragraph does its role and nothing else, and only the lock's terms are used.
4. Write into the file the researcher names. If they prefer not to touch the manuscript, write `.paper-stack/drafts/<section>.tex`.
5. Prose written under an older lock version is stale. Before reusing it, check it against the current lock's claims and terms.

## Stop instead of improvising

- **The outline looks wrong** (a missing step, or a paragraph without a role): stop and report it as an L3 finding. Do not reorder the story yourself.
- **A paragraph needs something the evidence lacks** (a claim, a number, related work, or an experimental detail): write the marker and report it. Do not fill it in.
- **The lock looks wrong:** report it. A new lock version needs the researcher's approval.

## Output

The drafted section. In the reply, list:

- The paragraphs written.
- The markers still open.
- Any deviation from the outline, with its reason.

The next modes are `unslop`, then `verify`.
