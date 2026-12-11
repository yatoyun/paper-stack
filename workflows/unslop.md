# Unslop (L4)

Edit existing prose so that a reviewer understands it on the first read, without changing what it claims.

The rules have stable IDs, U1 to U17, which `scripts/paper_audit.py flags`, `review` and `reflect` cite. When a rule is retired, its ID is never reused.

Read first: `principles/academic-writing.md`, and `references/rewrite-examples.md` for worked examples. A lock is not required.

## Steps

1. Read the passage as a whole. Also read the Terms table in `story-lock.md`, `claims.md` and `outline.md` when they exist. The outline says where each explanation lives (U5) and what each paragraph is for.
2. Collect candidates. Run `python3 -I -B <skill folder>/scripts/paper_audit.py flags <files>`. When a lock exists, also run `python3 -I -B <skill folder>/scripts/paper_audit.py terms <files> --lock .paper-stack/story-lock.md` for U6. The script finds candidates by their wording and catches only some U2 cases. Read the passage yourself for U1, U2, U5, U12, U13 and U15.
3. Judge each candidate in context with its rule's test. Many hits are fine as written. Do not ban words mechanically.
4. Edit. Keep the meaning, numbers, citations, claim strength and the actor.
5. Reread once for meaning, comparing each changed sentence with the original.
6. Report problems in higher layers instead of fixing them:
   - a claim stronger than its evidence (L1);
   - a paragraph without a role, or in the wrong place (L3).

## Rules

| ID | Pattern | Keep it when | Fix |
|----|---------|--------------|-----|
| U1 | A sentence that adds nothing: it repeats, announces or pads | Removing it loses a fact, a link or a needed signpost | Delete or merge |
| U2 | An evaluative word with no referent ("effective", "powerful", "comprehensive", "novel framework") | The sentence gives the mechanism or the number that makes it true | Replace it with a mechanism or a number already in the passage or in `claims.md`. Otherwise cut the word, or write `[NUMBER: ...]` |
| U3 | Overclaim ("significant", "robust", "superior", "state-of-the-art", "the first", "always", "consistently", "outperforms", "solves") | `claims.md` supports exactly this scope, and "significant" has a named test | Apply the claim's Allowed wording from `claims.md` when it exists. Otherwise report it as L1 with a proposed wording, and leave the sentence as it is |
| U4 | A causal connective that forces a link ("Therefore", "Thus", "Hence", "This shows that") | The previous sentence really implies this one | Restructure the chain, or report the missing premise as L1 |
| U5 | The same explanation in two places (introduction and discussion, or method and experiments) | The second is a one-clause reminder | Keep the one home from the outline and refer to it |
| U6 | Term drift: two names for one concept, or one symbol with two meanings | The other name belongs to a different work's method | Use the lock's term |
| U7 | Monotone rhythm: sentences of even length, or three sentences in a row that open with the same word | The repetition is deliberate parallelism | Split two-thought sentences, merge fragments, rebuild the given-new chain |
| U8 | AI-style wording. Words such as "delve", "pivotal", "crucial", "landscape", "showcase", "leverage", "seamless", "pave the way", "plays a key role", "it is worth noting". Inflated verbs ("serves as", "stands as", "boasts" instead of "is"/"has"). Abstract metaphor nouns ("substrate", "wedge", "nexus", "scaffolding", "north star", "flywheel", "ratchet"). Filler openers ("Moreover", "Notably"). Trailing "-ing" phrases that add no fact (", highlighting ..."). Generic conclusions ("opens new avenues"). "Not only X but also Y" and "from X to Y" used as rhetoric. Ideas forced into threes | The word is the precise technical term, as in "loss landscape" or "silicon substrate" | Say it plainly, or cut it |
| U9 | Attribution without a source ("recent studies have shown", "it is widely believed") | Never without a citation | Insert `[CITE: what is needed]`. Never supply a citation from memory |
| U10 | Stacked hedges ("may potentially", "could possibly suggest") | Never | One hedge that matches the claim's status |
| U11 | An action buried in a noun ("perform an evaluation of", "achieve an improvement in") | The noun is the term of art | Put the action in the verb |
| U12 | Emphasis in the wrong place: new information in the topic position, or the key point hidden mid-sentence | The sentence follows a deliberate parallel pattern | Reorder: old information first, new information last |
| U13 | An unclear reference: "this", "it" or "which" pointing at a whole clause, or a long noun stack | The referent is a single noun just before | Name the noun, and unpack the stack with prepositions |
| U14 | Signposting filler ("In this section, we will describe") | A thesis chapter overview, or a section where the reader would otherwise get lost | Start with the content |
| U15 | A design intent or an explanation written as an observed fact: a mechanism verb ("corrects", "resolves", "enables", "because", "by doing X") for an effect that was measured only as a score, or a comparison without its comparator or setting ("outperforms", "improves") | An analysis or an intervention in the paper isolates the mechanism, and the comparator and the setting are in the sentence or the one before | Write what was changed and what was measured, against what and where; put the explanation in its own marked sentence ("We suspect ..."). The rewrite usually narrows the claim, so apply it only as the claim's Allowed wording in `claims.md`. Otherwise propose it and report it as L1 |
| U16 | Boilerplate equation bloat in Method: numbered display equations defining standard off-the-shelf operations (`LayerNorm`, `MLP`, `Softmax`, standard `CrossEntropy`/`MSE`, linear projections) that bury the 1–3 core novel equations | The equation introduces a novel formulation, custom weighting, or non-standard constraint central to the contribution | Demote standard operations to crisp prose or inline notation; keep numbered display equations strictly for the core novel mechanism |
| U17 | Results/Ablation number dump without "So what?": reciting 5+ raw decimals from a table in one sentence, reporting a percentage, a point delta, or a 0–100 score with 2+ decimal places in prose, or listing scores with no interpretation of what they mean ("outperforms" alone is not one) | Never in main narrative prose (exact full-precision values belong in the table) | Lead with the question/claim, cite key deltas (`+2.4 AP`, `halves error`) at 1-decimal precision, and close with what hypothesis the result confirms, narrows, or refutes |

## Output

- For each edit: the location, the text before, the text after, and the rule ID.
- The number of edits per rule.
- The candidates kept on purpose, with the reason for each.
- The higher-layer problems found.

Never apply an edit that changes a number, a citation or a claim's strength, except to apply a claim's Allowed wording from `claims.md`. Report any other such edit instead.
