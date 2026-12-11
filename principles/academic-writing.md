# Academic writing (L3 and L4)

How to build paragraphs and sentences in English that a reviewer reads once and understands. Full citations are in `references/sources.md`.

## Paragraphs

One paragraph makes one point, and its first sentence tells the reader what the paragraph is for. Readers expect the topic or the context first and the conclusion to remember last (Mensh & Kording 2017, rule 3). What fills those positions depends on the paragraph's role. Papers at top venues do it like this:

- **Result and Ablation (tables hold precision; prose delivers the "So what?").** Open with the question tested or the main finding, naming what is compared, under which setting, and where it is shown. Do **not** recite every cell of a table with raw decimals in one sentence ("A gets 84.23%, B gets 81.47%, C gets 79.82%...")—tables hold exact precision, while prose highlights **deltas, trends, and magnitudes** (`+2.4 AP`, `halves false positives`, `closes 60% of the gap`) at consistent 1-decimal precision. Close every Result and Ablation paragraph with an explicit **"So what?"**: what hypothesis is confirmed, narrowed, or refuted, marking unisolated causes as speculation ("This suggests ..."). Report one comparison per paragraph (`paper_audit.py leakage --section Results` flags raw number dumps, percentages and 0–100 scores written with 2+ decimals, and takeaway-free numeric paragraphs). ResNet (He et al., CVPR 2016, Sec. 4.1) opens its plain-network and residual-network paragraphs by naming the depths it compares. Mask R-CNN (He et al., ICCV 2017, Sec. 4.2) gives each ablation a run-in heading that names the comparison, and opens with the sub-table it reads or with the design it tests. The Transformer paper (Vaswani et al., NeurIPS 2017, Sec. 6.2) opens with what it varied and says that the scores come from the development set.
- **Method (core equations only; zero boilerplate algebra).** Open with the component's name or the object it operates on, and explain the **intuition before the math**. Reserve numbered display equations (`\begin{equation}`) strictly for the **1–3 core novel mechanisms** that carry the paper's contribution. Standard off-the-shelf operations (`MLP`, `LayerNorm`, `BatchNorm`, `Softmax`, `ReLU`/`GELU`, standard `CrossEntropy` or `MSE`, trivial linear projections) belong in concise prose or inline notation—never bloat Method with numbered equations for boilerplate (`paper_audit.py leakage --section Method` flags boilerplate equations and excessive equation density). For core mechanisms, pair **text** (plain intuition), **equation** (human-readable notation), and **figure** (pointing to the matching accent-colored block) in repeating blocks (Black 2024; Huang). Close with what the step assumes or the design rationale, marked as a hypothesis when untested. ResNet (Sec. 3.1) opens with the mapping that a few stacked layers should fit, then states the residual reformulation as a hypothesis. The Transformer paper (Sec. 3.2.1) names its attention function, gives the computation, compares it with the common alternative, and gives the reason for scaling as a suspicion.
- **Introduction.** Open with context the reader shares, move from what is known to what is not (`L1 → L2 → L3`), and close with the gap or with how this paper fills it (`principles/storytelling.md`). Never drop to `L4` implementation details (`references/section-contracts.md`). In a CV or ML paper the gap is usually an observation, and the following paragraphs give the design rationale and the question, then the solution, one thread at a time ("Threads" in `principles/storytelling.md`).
- **Related Work.** Open each subsection or paragraph with a comparison axis or shared paradigm, synthesize prior methods along that axis, and close with 1–2 sentences stating the structural boundary between that paradigm and our approach. Never list papers sequentially (`A did X. B did Y.`).
- **Discussion or limitation.** Open with the finding or the weakness, weigh it against the evidence and the literature, and close with what it means for the claim. Dropout (Srivastava et al., JMLR 2014, Sec. 11) states its cost, the size of the cost and a major cause in three sentences.

Checks:

- Role test: the first sentence alone tells the reader what kind of paragraph this is and what it is about.
- Skim test: reading the first and the last sentence of each paragraph gives the section's argument.
- A paragraph earns its place by changing what the reader knows. If removing it loses nothing, remove it.

## Reader expectations

Gopen and Swan (1990) describe where readers expect to find things in a sentence. Use them to predict where a reader will stumble. They are not mechanical rules.

1. Keep the grammatical subject close to its verb. Move long interruptions elsewhere.
2. **Stress position:** end the sentence with the new information you want emphasized.
3. **Topic position:** start the sentence with the person or thing whose story it tells.
4. Put old information, already mentioned, in the topic position. It links back and frames what follows.
5. State the action of each clause in its verb. Write "We compare X with Y", not "A comparison of X with Y is performed".
6. Give context before asking the reader to take in something new.
7. Put the most important content where the structure puts emphasis.

## Given, then new

Each sentence picks up what the previous one ended with, and ends with what the next one needs.

Before: the topic changes with every sentence.

> Multiple instance learning is widely used in WSVAD. Noise can affect pseudo-labels. Vision–language models provide semantic information. We propose a knowledge transfer framework.

After: each sentence carries the previous one forward.

> Multiple instance learning provides weak supervisory signals for WSVAD. These signals may contain errors that propagate through pseudo-labeling. Such errors motivate the use of complementary semantic information from vision–language models. To integrate this information, we develop a generation-wise knowledge transfer framework.

In the second version, "signals", "errors" and "this information" open each sentence with something the reader already holds. The new material sits at the end. A real paper also needs evidence or a citation for each technical claim in such a chain.

### Across paragraph boundaries

The same Given-New chain governs **paragraph transitions** (enforced structurally by `outline.md`'s `Ends with` and `Bridge` columns and checked mechanically by `paper_audit.py flow`):

- The **first sentence** of paragraph $k$ MUST pick up the concept, problem, or conclusion from the closing sentence (`Ends with`) of paragraph $k-1$ before introducing paragraph $k$'s new claim.
- Carry over the exact concept or noun phrase organically rather than bolting on empty transition adverbs (`Moreover,`, `Furthermore,`, `Additionally,`, `However,`) to disguise an abrupt topic switch.

Before (abrupt boundary masked by a filler connective):
> ... [end of P1] Existing detectors fail when background regions outnumber foreground objects by 1000:1.
>
> [start of P2] Moreover, focal weighting modifies the standard cross-entropy loss with a modulating factor.

After (organic concept carry-over fulfilling the Bridge):
> ... [end of P1] Existing detectors fail when background regions outnumber foreground objects by 1000:1.
>
> [start of P2] This extreme foreground-background imbalance causes easy negative examples to dominate the gradient of standard cross-entropy loss.

Given-new fixes the order of the information, not the strength of the claims. Once the order works, check the verbs and the comparisons (next sections).

## Calibrated claims

The wording follows the claim's row in `claims.md`:

| Status | Write |
|--------|-------|
| `supported` | A plain statement with the number and where it is shown: "X raises AUC from 82.1 to 84.2 on dataset Y (Table 2)." |
| `insufficient` | The Allowed wording, such as a narrowed claim ("On dataset Y, X improves ..."). |
| `to-confirm` | Nothing until the researcher confirms: write `[EVIDENCE: confirm C<n>]`. |
| `untested` | Nothing, or a future-work sentence. |
| `contradicted` | Nothing. The story must change instead. |
| `mechanism` without isolating evidence | "We hypothesize that ...", kept in its own sentence and labeled as speculation. |

- Prefer narrowing the scope to adding hedges. Use one hedge per claim at most. A difference the runs do not separate from zero (`principles/scientific-rigor.md`), or an effect in the wrong direction, needs a narrowed or restated claim, never a hedge.
- Give the number instead of an intensifier such as "substantially" or "remarkably".
- "Significant" means statistically significant and needs the named test. Otherwise give the effect and its spread.

## Design, observation and explanation

Three kinds of statement look alike in English but need different evidence. Keep them in separate clauses or sentences.

| Kind | What it says | Typical wording | It needs |
|------|--------------|-----------------|----------|
| Design | What the authors built or changed, and what they meant it to do | "we add", "we replace", "to separate", "is designed to" | A description of the method |
| Observation | What was measured, against what, under which setting | "raised AP from 41.2 to 43.0", "was higher in all three seeds", "matched the baseline" | The comparison, the setting and the numbers |
| Explanation | Why the observation happened | "because", "corrects", "resolves", "enables", "by separating" | An analysis or an intervention that isolates the cause. Without one, mark it: "We suspect", "This suggests", "We hypothesize" |

The verb decides which kind a sentence is. "The module resolves occlusions" is an explanation, even when the paper measured only a score. Change the verb and add the comparison, and the sentence says what the evidence shows:

- Before: "The depth cue resolves occlusions between pedestrians."
- After: "Adding the depth cue raised AP on the crowded split from 41.2 to 43.0 without changing it measurably on the sparse split. We designed it to separate people who overlap, but we did not measure that separation."

A comparison needs its comparator and its setting. Without them, the reader assumes the strongest version:

- Before: "Our detector outperforms existing methods."
- After: "On the crowded split, our detector is 1.8 AP above the same detector without the depth cue. We did not run other published detectors on this split."

Papers at top venues keep the three apart:

- The Transformer paper (Sec. 3.2.1) cites an observation from earlier work (additive attention beats unscaled dot products when d_k is large), marks its explanation ("We suspect" that large dot products push the softmax into regions with tiny gradients, with a variance argument in a footnote), and then states the design (scale the dot products by 1/√d_k).
- ResNet states its design premise as a hypothesis in the introduction (residual mappings are easier to optimize), and in Sec. 4.1 marks its explanations of what it observed ("We argue", "We conjecture").
- Dropout (Sec. 7.1) states its account of co-adaptation as a hypothesis before it shows feature visualizations, and keeps the link to lower generalization error hedged.

When a design intent is written as the explanation, the paper can be wrong about why its method works. Batch Normalization (Ioffe & Szegedy, ICML 2015) was presented as a way to reduce internal covariate shift. Santurkar et al. (NeurIPS 2018) showed that the stability of layer input distributions has little to do with its success, and that it makes the optimization landscape smoother instead. Lipton & Steinhardt (2018, Sec. 3.1) use the case to show how an intuitive explanation can be off the mark. The method worked; the stated reason did not hold.

`references/rewrite-examples.md` rewrites an introduction paragraph and a results paragraph along these lines.

## Terms

- One name per concept, defined at first use, matching the Terms table in `story-lock.md`. Do not vary terms for style.
- One meaning per symbol, across the whole paper.

## Sentences

- Split a sentence that carries two thoughts. Keep a long sentence that carries one thought. Give a key point a short sentence.
- Vary openers through the given-new chain, not through synonyms. Repeat an opener on purpose only for parallel items.
- Use the plain word ("use", not "utilize"). Name the mechanism or the number instead of an evaluative adjective.
- Make every "this" name its noun: "this gap", "this filtering step". Never use "this" or "which" to point at a whole clause.
- Break long noun stacks with prepositions: "a module that refines pseudo-labels for video anomaly detection".
- Avoid overusing em-dashes (`—` / `---`); prefer a colon, parentheses, comma, or a second sentence (`paper_audit.py flow` flags heavy dash usage).

## Conventions in computer vision and machine learning papers

- "We" for the authors' actions, and let the method—not the authors—perform algorithmic steps ("The encoder projects...", not "We project...") (Black 2024). Present tense for what the paper shows and for general facts ("Table 2 shows"). Past tense for specific experiments ("We trained for 30 epochs"). Do not switch tense within a paragraph without one of these reasons.
- Never use contractions (`don't`, `can't`, `isn't`, `won't`) or exclamation marks (`!`) in manuscript prose (Black 2024; checked statically by `paper_audit.py leakage`).
- Define an acronym at first use, in the abstract and again in the body. Do not define one that appears only once.
- State what "±" means: standard deviation or standard error, and over how many seeds or runs. Use the same number of decimals within a table.
- Do not start a sentence with a symbol or a numeral.
- Do not use a citation as a noun ("[12] showed"), and never start a sentence with `\cite{...}` (Black 2024). Write "He et al.~\cite{he2016} showed", or rephrase.
- LaTeX: put a non-breaking space before references and citations (`Table~\ref{tab:main}`, `method~\cite{key}`). Use one reference style throughout ("Table 2", "Fig. 3", "Sec. 4"). Do not italicize `et al.` or `e.g.`.
- A closing roadmap paragraph ("The rest of this paper is organized as follows") wastes space in a short conference paper and should be cut (Peyton Jones; Black 2024). A thesis chapter benefits from a short overview.
