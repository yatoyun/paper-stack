# Rewrite examples

An introduction paragraph and a results paragraph, before and after, for one fictional study. The study, its dataset and its numbers are invented for this file, and it is not one of the evaluation cases. Do not reuse its numbers or its wording. Each change names the rule it applies and, where one exists, a paper at a top venue that makes the same move (`references/sources.md`). Use the examples to see the moves, not as templates: fit the roles and the order to the paper at hand.

## The study

A pedestrian detector gains a depth-aware fusion module (DAF) that feeds a monocular depth estimate into its feature pyramid. The fictional dataset CrowdWalk has a crowded split, where people overlap, and a sparse split. Each configuration ran with three seeds, and checkpoints were selected on the validation split. A control feeds the module a random depth map.

| Configuration | Crowded AP | Sparse AP |
|---|---|---|
| Baseline | 41.2 ± 0.4 | 52.8 ± 0.2 |
| + DAF | 43.0 ± 0.3 | 52.9 ± 0.3 |
| + DAF, random depth | 41.3 ± 0.5 | 52.7 ± 0.2 |

Mean ± sample standard deviation over three seeds. Paired per-seed differences, with their 95% confidence intervals:

- crowded, DAF minus baseline: +1.8 (1.55 to 2.05), higher in all three seeds;
- crowded, random depth minus baseline: +0.1 (−0.15 to 0.35);
- crowded, DAF minus random depth: +1.7 (1.20 to 2.20);
- sparse, DAF minus baseline: +0.1 (−0.15 to 0.35).

DAF adds 3 ms per image at inference.

## Introduction paragraph

Before:

> Pedestrian detection has attracted much attention, and many powerful detectors have been proposed. However, crowded scenes remain challenging. Depth is an important cue that humans use to understand scenes. In this paper, we delve into depth and propose DAF, which resolves occlusions by injecting depth into the feature pyramid and achieves state-of-the-art performance.

After:

> On CrowdWalk, a standard pedestrian detector loses about a fifth of its accuracy where people overlap: it reaches 52.8 AP on the sparse split but 41.2 AP on the crowded split. People who overlap in an image often stand at different distances from the camera [CITE: evidence that overlapping pedestrians differ in depth]. We therefore feed a monocular depth estimate into the feature pyramid of the same detector (depth-aware fusion, DAF). DAF raises AP on the crowded split to 43.0 without changing it measurably on the sparse split, and a random depth map gives no measurable gain. We designed DAF to separate overlapping people but did not measure that separation, so we report where the gain occurs, not how it arises.

| Change | Rule | The same move in |
|---|---|---|
| The paragraph opens with the gap measured on the paper's own data, not with praise for the field | Introduction role in `principles/academic-writing.md`; U2, U8 | ViT, Sec. 1, which gives the measured shortfall on mid-sized data before saying when the picture changes |
| The paragraph now runs on one effect thread: the observation (the crowded split's gap), the rationale (overlapping people often stand at different depths, with a marker until a source is found), the question (does depth information, rather than an extra input, raise AP where people overlap?), the solution (DAF) and the test (the random-depth control). The control answers that question only; whether people stood at different depths, or whether occlusion errors fell, stays untested, as the last sentence says | "Threads" in `principles/storytelling.md` | Mask R-CNN, Sec. 4.2, whose RoIWarp control keeps the bilinear sampling and changes only the quantization |
| The insight is a claim about the world, so it carries a marker until a source is found | Rule 1 in `SKILL.md` | |
| "resolves occlusions" becomes the measured change, and the intent becomes a design sentence | "Design, observation and explanation"; U15 | Transformer, Sec. 3.2.1 |
| "state-of-the-art" is cut: only one baseline was run | U3 | |
| The scope sits where the claim is made: the crowded split gains, the sparse split does not measurably change | "Results that limit the claim" in `principles/storytelling.md` | ViT, Sec. 1 |
| The last sentence says what was not measured | "Calibrated claims" | ResNet, Sec. 4.1, which marks its explanation of the degradation as a conjecture |

## Results paragraph

Before:

> Table 3 shows the results. DAF significantly outperforms the baseline and the other variants, improving crowded AP by 1.8 and sparse AP by 0.1, and the random-depth variant only gets 41.3, which demonstrates that depth corrects occlusion errors, while DAF adds only 3 ms of latency.

After, as two paragraphs:

> **Effect of DAF.** Table 3 compares the baseline with and without DAF on the CrowdWalk test set (mean ± standard deviation over three seeds; checkpoints selected on the validation split). On the crowded split, DAF raises AP from 41.2 ± 0.4 to 43.0 ± 0.3. The per-seed gain is 1.8 AP (95% CI 1.55 to 2.05), and DAF is higher in all three seeds. On the sparse split, the per-seed difference is 0.1 AP (95% CI −0.15 to 0.35), so the three seeds do not show a difference there. Only the crowded split, where people overlap, shows a gain.
>
> **Depth or an extra input?** DAF adds an input channel as well as depth information. To separate the two, we fed the same module a random depth map. On the crowded split, this control reaches 41.3 ± 0.5 AP, 0.1 above the baseline (95% CI −0.15 to 0.35) and 1.7 below DAF (95% CI 1.20 to 2.20). The gain therefore depends on the depth values, not on the extra channel alone. We suspect that DAF helps by separating people who stand at different depths, which would explain why only the crowded split gains; we have not tested this.

The 3 ms of latency moves to the paragraph on cost.

| Change | Rule | The same move in |
|---|---|---|
| One comparison per paragraph, each with a run-in heading that names it | Result role; one message per paragraph | Mask R-CNN, Sec. 4.2 |
| The paragraph opens with what is compared, the split, the statistic and how checkpoints were chosen | Result role; "Test hygiene" in `principles/scientific-rigor.md` | ResNet, Sec. 4.1 and the caption of its Table 2; Transformer, Sec. 6.2, which names the development set |
| "significantly" is cut because no test was run. The interval and the per-seed count replace it | U3; "Variance" in `principles/scientific-rigor.md` | |
| The sparse result stays next to the crowded one and sets the scope | "Results that limit the claim" | Mask R-CNN, Sec. 4.2, which gives the numbers for the designs it did not choose |
| "demonstrates that depth corrects occlusion errors" becomes what the control shows: the module fed estimated depth beats the same module fed random depth. Whether people stood at different depths, or whether occlusion errors fell, is a different question, so the mechanism stays a marked hypothesis | "Design, observation and explanation"; U15; "Threads" | Transformer, Sec. 3.2.1 ("We suspect"); ResNet, Sec. 4.1 ("We argue", "We conjecture") |
| The latency leaves the paragraph | One message per paragraph | |
