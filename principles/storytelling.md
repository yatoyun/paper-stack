# Storytelling (L2)

How to choose and order what a paper says. Full citations are in `references/sources.md`.

## One central message

- A paper carries one central contribution, and the title states it (Mensh & Kording 2017, rule 1; Black 2024: **Goal → Problem → Solution**). Test: could a reader state it in one sentence a year later? Several results are fine when one link ties them together.
- Communication is part of the scientific contribution itself: committees legitimately reject strong ideas when the logic or presentation prevents readers from understanding or reproducing them (Durand, MIT CSAIL).
- In a CV or ML paper, that link is usually a thread from an observed problem through a design rationale and a question to the solution and the comparison that answers it. In a short method paper, one thread carries it, or two connected ones ("Threads" below).
- Write for a researcher in the broader field (computer vision or machine learning) who does not know your subfield (rule 2). For a thesis, the reader is the committee. `principles/reader-load.md` covers what that reader can hold.

## Context, content, conclusion at every scale

- Rule 3 applies the same three-part shape to the whole paper, to each section, and to each paragraph:
  - **Whole paper:** the introduction is the context, the results are the content, and the discussion is the conclusion.
  - **Paragraph:** the first sentence gives the topic or the context, the body delivers the new content, and the last sentence gives the conclusion to remember. Which sentence carries the point depends on the paragraph's role (`principles/academic-writing.md`, "Paragraphs").
- Missing context makes the reader ask "why am I told this?". A missing conclusion makes them ask "so what?".
- Order the paper by the logic of the argument, never by the history of the work.

## No zig-zag, and parallel structure

- Only the central idea may come back more than once (rule 4). Every other topic lives in one place, and related topics sit next to each other.
- Parallel points get parallel structure: the contributions list, the results subsections and the ablations follow the same order.
- Use one term per concept. Readers take a synonym to mean a different thing.

## The parts

- **Abstract** (rule 5): context that narrows from the field to the gap, "Here we" and the approach, the key results with numbers, then the answer to the gap and why it matters. It goes broad, then narrow, then broad. Do not give results before the reader can understand them. Stay at `Max zoom = L3` (`references/section-contracts.md`): Focal Loss / RetinaNet (Lin et al., ICCV 2017 Best Student Paper) states the two-stage vs. one-stage gap, names extreme foreground-background class imbalance as the central cause (`L2`), states the conceptual reshaping of cross-entropy (`L3`), and closes with the speed/accuracy payoff—without leaking network depths, hyperparameters, or module internals.
- **Introduction** (rule 6): narrow step by step (`L1 → L2 → L3`), following Adelson's 4-step arc (Freeman 2018): (1) state the problem and why the audience should care, (2) state existing solutions and why they are structurally unsatisfactory, (3) present your conceptual solution and why it addresses the root cause, and (4) situate related boundaries cleanly. Each paragraph moves from context to what is known to what is not known, and hands off via an explicit `Bridge` to the next paragraph.
  - A useful question sequence: what the problem is, why it matters, why it is hard, why it is still unsolved, and the key parts of the approach and its results, including limitations (Widom).
  - ML papers then list contributions. Make each one specific enough to be proven wrong, and point each to where the paper shows it (Peyton Jones).
  - **Zoom ceiling:** Never drop to `L4` (equations, loss breakdowns, implementation pipelines) in the Introduction (`references/section-contracts.md`).
- **Related Work**: organize by explicit taxonomy/comparison axes, not by sequential paper summaries (`A did X. B did Y.`). Keep mentions of your own approach to 1–2 contrastive sentences at the end of each subsection.
- **Results** (rule 7): a sequence of declarative statements that connect logically and convince the reader that data and logic support the central claim. The statements can become subsection titles or figure titles. In each paragraph, the middle gives the data and the logic for one question, and the last sentence answers it. Results that limit the claim belong here too (next section).
- **Discussion & Conclusion** (rule 8): how the gap was filled, the limits of the interpretation, and the relevance to the field. The first paragraph summarizes the findings. Each later paragraph takes one strength or weakness and weighs it against the literature. The conclusion does not repeat the abstract (Widom), and **never ends with a weak "Future work" shopping list** of unimplemented ideas (Freeman 2018)—reviewers give zero partial credit for ideas you did not test.

## Results that limit the claim

A result that limits the central claim is part of the story: it tells the reader where the claim holds. The NeurIPS Paper Checklist asks that claims match how far the results can be expected to generalize, and that authors reflect on the scope of their claims, for example when they tested few datasets or runs. Papers at top venues put such results in three places:

- **The introduction, as the scope.** ViT (Dosovitskiy et al., ICLR 2021, Sec. 1) first reports that on mid-sized data such as ImageNet its models trail ResNets of similar size by a few points, gives a hedged reason, and then names the condition under which the picture changes: training on larger datasets of 14M to 300M images. The unfavorable result becomes the boundary of the claim.
- **The results, next to the result it limits.** ResNet (He et al., CVPR 2016, Sec. 4.2) reports that its 1202-layer network tests worse than its 110-layer network despite similar training error, and argues that overfitting is the reason. The Transformer paper (Vaswani et al., NeurIPS 2017, Sec. 6.2) reports variants of its base model that do worse, such as single-head attention. Mask R-CNN (He et al., ICCV 2017, Sec. 4.2) gives the numbers for the designs it did not choose.
- **The conclusion, as a cost.** Dropout (Srivastava et al., JMLR 2014, Sec. 11) states that dropout networks typically take two to three times longer to train, and names a major cause.

Order the comparisons so that the reader can tell which change produced which result. Change one thing at a time against a named base, as the Transformer's Table 3 varies one part of the base model per row. When two things changed at once, say so where the result appears. Put the result that bounds the claim right after the result it bounds, and say what the bound means for the claim. The limitations section then collects the bounds again; it does not replace them.

Montagnes, Montagnes and Yang (2022), whose method follows, say the same: present negative results in the paper or in the supplement, and never throw away results that disagree with the take-home messages.

## Writing backwards

From Montagnes, Montagnes and Yang (2022). Use it when the experiments are mostly done.

1. Decide the take-home messages before writing anything. Keep one, or at most three, and let them rest on one thread, two at most ("Threads"). Lay out the draft figures and tables as a storyboard.
2. Fix the order of the messages. That order sets a parallel structure for every section.
3. Results: report the data that bear on the messages, including the data that limit them. Save data that bear on no message for the supplement or another paper. When a result disagrees with a message, revise the message to include it; never drop the result (their Step 2 and Table 2).
4. Methods: describe only what produced the reported results.
5. Discussion, before the introduction: synthesize the messages in the planned order, without repeating the results.
6. Introduction: end with the questions or hypotheses that the messages answer.
7. Then the abstract, then the title. Finally, read the paper forwards as a reader would.

Choose the messages from the evidence, not from the story you hoped for. A story chosen after the fact can turn into a hypothesis written to fit the results, and a good story cannot rescue weak data.

## The protagonist

The same evidence supports different stories, depending on what stands at the center:

- **Problem-led:** the hero is a problem the field has, such as noisy pseudo-labels.
- **Discovery-led:** the hero is a finding, such as two knowledge sources being complementary.
- **Mechanism-led:** the hero is how the method works, such as generation-wise transfer.

The protagonist decides the title, Figure 1, the order of the contributions, and which experiment leads the results. Each protagonist is a premise to test against `claims.md`, not a fact. `workflows/arena.md` makes protagonists compete.

## The spine

`Context → Gap → Insight → Approach → Evidence → Implication`

The insight is the bridge: why the authors expected this approach to close this gap. Without it, the method looks arbitrary, and the story lacks logical necessity. Figure 1 carries the central message, because many readers look at it before they read.

## Threads

The spine's gap, insight, approach and evidence are carried by threads. A thread follows one question that the reader can hold, from the observation that raises it to the comparison that answers it. It has four parts:

| Part | What it is | What it needs |
|------|------------|---------------|
| Observation | A measured problem or phenomenon, shown on data before the method appears | An E-ID: a pilot result, a failure case or a measured gap |
| Rationale and question | Why the authors expected their design to help, and the question the experiments must answer | Design intent, a claim of kind `method`. It is a `mechanism` claim only in a mechanism thread (below) |
| Solution | The method, designed from the rationale | A `method` claim |
| Test | The comparison that answers the question | The prediction; what it is compared with, and what that control keeps the same; and how far the result lets the paper speak |

A Test, written out for the study in `references/rewrite-examples.md`: "Prediction: if the depth values matter, the module fed estimated depth beats the same module fed random depth on the crowded split. Control: random depth, which keeps the module and its extra input channel. Shows: the gain depends on the depth values. Does not show: that overlapping people stand at different depths, or that occlusion errors fell."

There are two kinds of thread:

- **Effect thread.** The paper claims what the method does, such as "feeding estimated depth raises AP on crowded scenes, and random depth does not". The rationale explains the design, and the test compares the method with controls. The rationale stays design intent: the paper never states it as the measured cause of the observation.
- **Mechanism thread.** The paper also claims why: why the observation happens, or how the method produces its effect. That claim is of kind `mechanism`, and its test needs a prediction that a competing explanation would not make, so that the result tells the two apart. Without such a test, the text gives the explanation as a hypothesis.

Papers at top venues show both kinds:

- **A mechanism thread whose test rules out a competitor.** ResNet (He et al., CVPR 2016) observes that deeper plain networks reach higher training error, so the degradation is not overfitting (Sec. 1, Fig. 1). It hypothesizes that a residual mapping is easier to optimize, and adds shortcut connections. The training curves answer that question: the 34-layer plain network has higher training error than the 18-layer one throughout training, and with shortcuts the order reverses (Sec. 4.1, Fig. 4). Training error, not test error, separates a difficulty of optimization from overfitting. A second analysis answers a narrower question: the residual functions respond weakly, which supports the design view that they stay close to zero (Sec. 4.2, Fig. 7). Each figure answers its own question.
- **Two threads under one goal, each with a control that keeps one thing the same.** Mask R-CNN (He et al., ICCV 2017) extends a detector to instance masks. RoIPool quantizes coarsely, so features are misaligned, and RoIAlign removes the quantization. RoIWarp also samples bilinearly but still quantizes; it performs on par with RoIPool and much worse than RoIAlign, so the alignment, not the sampling, carries the gain (Sec. 4.2, Table 2c). Per-pixel multi-class prediction couples masks with classes, and per-class binary masks decouple them; the coupled variant loses 5.5 mask AP (Table 2b).
- **Diagnostic root cause to one targeted fix.** Focal Loss / RetinaNet (Lin et al., ICCV 2017) identifies why dense one-stage detectors lag two-stage detectors (extreme foreground-background imbalance) and introduces one focused loss modification rather than stacking unrelated architectural tricks.
- **Several design perspectives, one thread.** MAE (He et al., CVPR 2022) asks what makes masked autoencoding different between vision and language, and answers from three perspectives: the architecture, a gap that ViT had already closed; the information density; and the role of the decoder. The analysis leads to one design, so the paper still runs on one thread.
- **A test of necessity.** Santurkar et al. (NeurIPS 2018) took the claim that batch normalization works by keeping the distributions of layer inputs stable. If that stability were necessary, destroying it should remove the gain. They added noise after each batch normalization layer that changed the distributions at every step, and the network still trained nearly as well as with standard batch normalization (Sec. 2.1, Fig. 2). A higher score could not have told the two explanations apart.

For a short CV or ML method paper, the default is one thread, or two connected ones:

- A second thread must serve the same goal as the first, or arise from it. The introduction says how the two connect.
- Three or more threads read as a collection of tricks. The reader cannot tell which part carries the result, and reviewers ask for the source of each gain (Lipton & Steinhardt 2018, Sec. 3.2). When the contributions list has three or more items, find the thread they share, turn the rest into implementation details or ablations, or move one to another paper. The researcher decides which.
- A thesis carries one thread per chapter or per part, each with its own observation, question and test.
- A contribution that belongs to no thread is a candidate for the appendix.
- A thread without its observation looks like a solution in search of a problem. Show the observation on data, often in Figure 1 or the introduction.
- A comparison answers only its own question. Write what it shows and what it does not, as the Test above does ("Design, observation and explanation" in `principles/academic-writing.md`).
- An explanation formed after seeing the results still needs a test that could have failed; otherwise present it as an interpretation.

The introduction tells each thread in order: observation, rationale and question, solution, result. The results answer each thread's question with its comparison, and say how far the answer goes.

## Traps specific to machine learning papers

From Lipton and Steinhardt (2018):

- **Explanation versus speculation.** An intuition is presented as if it were an established explanation. Label speculation as such and keep it apart, in its own paragraph or section, with the uncertainty stated. `principles/academic-writing.md`, "Design, observation and explanation", shows how the verb decides which one a sentence claims.
- **Unclear sources of gains.** Several changes ship together without ablations, so a gain from tuning gets credited to the architecture. Claim only what the ablations isolate.
- **Mathiness.** Math is used to impress rather than to clarify. Keep a formalism only when it predicts something or drives the method.
- **Misused language.** Suggestive names (often human-like), loose use of established terms, and suitcase words such as "understanding" or "reasoning". Define them, or choose a precise word.

## Thesis and conference paper

The spine is the same. In a thesis, each chapter has its own context, content and conclusion, and each contribution in chapter 1 maps to a chapter. Background may be longer, but every background section must serve the gap.
