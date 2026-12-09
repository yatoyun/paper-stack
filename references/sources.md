# Sources

Where the ideas in this skill come from, and where each one is used. Every entry was opened and checked in December 2026. No text or code was copied from the two skill repositories. The papers are summarized in this skill's own words; quote from the originals, not from these files.

## Design notes

The design notes this skill was built from supplied:

- the four layers;
- the pipeline with the researcher's approval gate;
- the seven questions in `workflows/architect.md`;
- the claim-evidence matrix;
- the three story protagonists and the five arena criteria;
- the given-new example in `principles/academic-writing.md`;
- the categories of AI-style prose behind U1 to U7;
- the weights in `evals/rubric.md`.

## Skill repositories

| Source | License | Used in | What was taken |
|--------|---------|---------|----------------|
| pstack, in cursor/plugins: https://github.com/cursor/plugins/tree/main/pstack | MIT | `workflows/`, `principles/reader-load.md`, `references/hosts.md` | The separation of design, generation, attack, verification and learning. From the arena skill: a rubric hidden from candidates, a judge from another model family, a base plus hand-made grafts, and a return to the frame when candidates diverge. From interrogate: keep only proven findings, and do not fix them. From swarm: one result per slice, where a gap is not a pass. From unslop: stable rule IDs. From benchmark-checklist: write the claim first, then question the number. From reflect and correct: mistake classes and the order architecture, check, test, text. From minimize-reader-load: the two axes. From the Claude Code harness notes: a host mapping table. |
| K-Dense-AI scientific-agent-skills: https://github.com/K-Dense-AI/scientific-agent-skills | MIT | `references/state-files.md`, `principles/scientific-rigor.md`, `workflows/verify.md`, `workflows/review.md` | Typed IDs and claim statuses; unverified sources stay unverified and out of the prose; memory and search snippets do not verify; gates that only a person can pass; the five-part review comment (location, observation, evidence, why it matters, requested action); word-list hits as warnings, not errors. Biomedical reporting guidelines were left out. |

## Writing and rigor

| Source | Used in |
|--------|---------|
| Mensh B, Kording K. Ten simple rules for structuring papers. PLoS Computational Biology 13(9): e1005619, 2017. https://doi.org/10.1371/journal.pcbi.1005619 | `principles/storytelling.md`; `principles/academic-writing.md` (rule 3 at the paragraph scale, rule 7 for results paragraphs); `workflows/outline.md` |
| Gopen GD, Swan JA. The science of scientific writing. American Scientist 78(6): 550–558, 1990. Link to the article: https://georgegopen.com/scientific-writing-articles/ | `principles/academic-writing.md` |
| Montagnes DJS, Montagnes EI, Yang Z. Finding your scientific story by writing backwards. Marine Life Science & Technology 4(1): 1–9, 2022. https://doi.org/10.1007/s42995-021-00120-z (open access: https://pmc.ncbi.nlm.nih.gov/articles/PMC10077155/) | `principles/storytelling.md` (writing backwards; Step 2 and Table 2: report negative results, never discard results that disagree with the messages); `workflows/architect.md` step 5 |
| Lipton ZC, Steinhardt J. Troubling trends in machine learning scholarship. arXiv:1807.03341, 2018. https://arxiv.org/abs/1807.03341 | `principles/storytelling.md`; `principles/scientific-rigor.md`; `principles/academic-writing.md` (Sec. 3.1, the batch normalization example); `workflows/interrogate.md` |
| NeurIPS Paper Checklist. https://neurips.cc/public/guides/PaperChecklist. It changes every year; check the current version. The items on claims and limitations were read in the 2026 version. | `principles/scientific-rigor.md` (limitations, statistics, reproducibility, LLM declaration); `principles/storytelling.md` (claims that match how far results generalize) |
| NeurIPS 2025 Reviewer Guidelines, review form item "Summary": the authors should generally agree with a well-written summary. https://neurips.cc/Conferences/2025/ReviewerGuidelines | `workflows/review.md`; `evals/rubric.md` (reader summary) |
| Peyton Jones S. How to write a great research paper. https://www.microsoft.com/en-us/research/academic-program/write-great-research-paper/ | `principles/storytelling.md` (contributions); `principles/academic-writing.md` (roadmap paragraph) |
| Widom J. Tips for writing technical papers, 2006. https://cs.stanford.edu/people/widom/paper-writing.html | `principles/storytelling.md` (introduction questions, conclusions) |

## Papers at top venues cited as examples

The cited sections were read in the papers' text (ar5iv, or the publisher's PDF), and each venue was checked on the publisher's page or the arXiv record. The skill describes what these papers do in its own words; it copies no paragraph.

| Source | What it shows | Used in |
|--------|---------------|---------|
| He K, Zhang X, Ren S, Sun J. Deep residual learning for image recognition. CVPR 2016, pp. 770–778. arXiv:1512.03385. https://openaccess.thecvf.com/content_cvpr_2016/html/He_Deep_Residual_Learning_CVPR_2016_paper.html | A mechanism thread: the degradation observed on training error (Sec. 1, Fig. 1), the hypothesis that residual mappings are easier to optimize, the shortcut, and training curves that answer the optimization question (Sec. 4.1, Fig. 4). The small layer responses answer a narrower question, whether the residual functions stay close to zero as the design assumed (Sec. 4.2, Fig. 7). Results paragraphs that open with the networks compared (Sec. 4.1); explanations marked "We argue" and "We conjecture"; a worse 1202-layer result kept in the text (Sec. 4.2) | `principles/academic-writing.md`; `principles/storytelling.md`; `references/rewrite-examples.md`; the bibliography of `evals/cases/fictional-nightseg` |
| Vaswani A, Shazeer N, Parmar N, Uszkoreit J, Jones L, Gomez AN, Kaiser Ł, Polosukhin I. Attention is all you need. Advances in Neural Information Processing Systems 30 (NeurIPS 2017). arXiv:1706.03762 | A method paragraph that names the component, computes it, compares it and marks its reason "We suspect" (Sec. 3.2.1); variations of one base model per row, scored on the development set, with worse variants reported (Sec. 6.2, Table 3) | `principles/academic-writing.md`; `principles/storytelling.md`; `references/rewrite-examples.md` |
| Dosovitskiy A, et al. An image is worth 16x16 words: Transformers for image recognition at scale. ICLR 2021. arXiv:2010.11929 | An unfavorable result in the introduction, with a hedged reason and the condition under which it changes (Sec. 1) | `principles/storytelling.md`; `references/rewrite-examples.md` |
| He K, Gkioxari G, Dollár P, Girshick R. Mask R-CNN. ICCV 2017, pp. 2961–2969. arXiv:1703.06870 | Two threads under one goal: misalignment from RoIPool and RoIAlign; coupled mask and class prediction and per-class binary masks (Sec. 1). RoIWarp as a control that keeps the bilinear sampling and changes only the quantization (Sec. 4.2, Table 2c). One ablation per run-in heading, with the numbers for the designs not chosen and closing sentences marked "This suggests" (Sec. 4.2) | `principles/academic-writing.md`; `principles/storytelling.md`; `references/rewrite-examples.md` |
| Srivastava N, Hinton G, Krizhevsky A, Sutskever I, Salakhutdinov R. Dropout: a simple way to prevent neural networks from overfitting. Journal of Machine Learning Research 15(56): 1929–1958, 2014. https://jmlr.org/papers/v15/srivastava14a.html | The co-adaptation account stated as a hypothesis before the feature visualizations (Sec. 7.1); the training-time cost, its size and a major cause in the conclusion (Sec. 11) | `principles/academic-writing.md`; `principles/storytelling.md` |
| Ioffe S, Szegedy C. Batch normalization: accelerating deep network training by reducing internal covariate shift. ICML 2015, PMLR 37: 448–456. arXiv:1502.03167 | A design intent, reducing internal covariate shift, presented as how the method works (abstract) | `principles/academic-writing.md` |
| Santurkar S, Tsipras D, Ilyas A, Madry A. How does batch normalization help optimization? Advances in Neural Information Processing Systems 31 (NeurIPS 2018). arXiv:1805.11604 | The stability of layer input distributions has little to do with the success of batch normalization (abstract); a test of necessity, in which noise added after each batch normalization layer destroys the stability and training nearly matches standard batch normalization (Sec. 2.1, Fig. 2) | `principles/academic-writing.md`; `principles/storytelling.md` |
| He K, Chen X, Xie S, Li Y, Dollár P, Girshick R. Masked autoencoders are scalable vision learners. CVPR 2022, pp. 16000–16009. arXiv:2111.06377 | Three design perspectives on how vision differs from language (the architecture, a gap that ViT had closed; the information density; the decoder's role) that lead to one design (Sec. 1) | `principles/storytelling.md` |
