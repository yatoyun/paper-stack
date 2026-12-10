# Top-Venue Table and Figure Patterns (CVPR / ICCV / ECCV / NeurIPS / ICLR)

Concrete visual and tabular conventions distilled from award-winning computer vision and machine learning papers (ResNet, Mask R-CNN, MAE, ConvNeXt, Focal Loss) and visualization standards (Rougier et al. 2014; Fear `booktabs`; Huang; Wan 2023). Full citations live in `references/sources.md`.

Use this reference in `write` (when authoring LaTeX/Markdown tables and Method/Results/Ablation prose), `figure` (when designing the 10 diverse visual candidates), and `unslop` / `reverse-outline` (when auditing readability).

## 1. LaTeX Table Craftsmanship

A table should let a busy reviewer read the verdict in 3 seconds without squinting or doing mental subtraction. Enforce these rules (checked statically by `paper_audit.py tables`):

1. **Booktabs only, zero vertical rules (`|`).** Use `\toprule`, `\midrule`, `\bottomrule`, and `\cmidrule(lr){a-b}` (Fear, `booktabs`). Never use `\hline` or vertical pipes.
2. **Direction arrows in every metric header.** Mark whether higher or lower is better (`Acc $\uparrow$`, `mAP $\uparrow$`, `FID $\downarrow$`, `Latency (ms) $\downarrow$`).
3. **Visual hierarchy for instant scanning.**
   - **Bold** (`\textbf{...}`) the best result in each column; **underline** (`\underline{...}`) the second-best when helpful.
   - Tint the default or proposed configuration row in subtle gray (`\rowcolor{gray!12}` or `\definecolor{defaultrow}{gray}{0.92}`), and say so in the caption, as MAE Table 1 does ("Default settings are marked in gray").
   - Add inline deltas (`\scriptsize\textcolor{teal}{(+2.4)}` or a dedicated `$\Delta$` column) on key comparisons so the reader never subtracts two decimals in their head.
4. **Consistent, restrained decimal precision.** Use 1 decimal place for percentages (`88.4`, not `88.413`) and keep the exact same decimal count down every column. Never mix `88.4` and `85.12` in one column.
5. **Takeaway-first, self-contained captions.** Never write `\caption{Ablation study.}`. Open with a bold 1-line finding, then state the dataset/split, default setting (gray row), and metric units.

### Pattern T1: Component-Matrix Ablation Table (`\checkmark` grid)

Replace repetitive verbose row names (`Ours w/o A`, `Ours w/o B`, `Ours + A + B`) with compact binary component columns (`\checkmark` vs blank) grouped cleanly with `\cmidrule`:

```latex
\begin{tabular}{ccc|cc} % <-- WRONG: do not use |; use \cmidrule below!
```

Correct `booktabs` version (zero vertical rules):

```latex
\begin{table}[t]
\centering
\caption{\textbf{Component ablation on Benchmark-X (val).} Combining module A and module B adds +3.8 Acc over the baseline; adding module C further improves AP (+1.6) at negligible latency cost. Default configuration is shaded in gray.}
\label{tab:ablation-components}
\small
\setlength{\tabcolsep}{7pt}
\begin{tabular}{ccccccc}
\toprule
\multicolumn{3}{c}{Components} & \multicolumn{2}{c}{Accuracy} & \multicolumn{2}{c}{Efficiency} \\
\cmidrule(lr){1-3} \cmidrule(lr){4-5} \cmidrule(lr){6-7}
A & B & C & Acc ($\uparrow$) & $\Delta$ & AP ($\uparrow$) & FPS ($\uparrow$) \\
\midrule
           &            &            & 84.6 & --    & 71.2 & \textbf{42.1} \\
\checkmark &            &            & 86.9 & +2.3  & 72.8 & 40.8 \\
           & \checkmark &            & 85.4 & +0.8  & 72.1 & 41.5 \\
\checkmark & \checkmark &            & \underline{88.4} & +3.8  & \underline{74.0} & 39.9 \\
\rowcolor{gray!12}
\checkmark & \checkmark & \checkmark & \textbf{89.1} & \textbf{+4.5} & \textbf{75.6} & 39.4 \\
\bottomrule
\end{tabular}
\end{table}
```

### Pattern T2: Multi-Subtable Ablation Grid (MAE Table 1 / Mask R-CNN Table 2 style)

When ablating 3–6 independent design choices (e.g., mask ratio, decoder depth, target normalization, loss weight), pack them side-by-side in a single double-column `table*` using `\subfloat` / `subtable`, with one shared gray default row across all sub-tables and a single caption listing all default settings (MAE Table 1). Mask R-CNN Table 2 adds a takeaway to each sub-table caption ("Better backbones bring expected gains: ..."). Readers scan all design axes at once without flipping pages.

### Pattern T3: Main SOTA Comparison Table

Group competing methods by paradigm or backbone regime using `\midrule` (and italic group headers like `\multicolumn{6}{l}{\textit{Two-stage detectors}} \\`), never one flat 20-row wall. Put `Ours` at the bottom of its fair-comparison group shaded in light gray so the reader compares like with like.

## 2. Top-Conference Figure Patterns

A top-venue figure makes an **argument**, not a passive illustration (Rougier et al. 2014; Wan 2023). Every figure must pass the **5–15 second scan test**: a reviewer who only reads the figures and captions should grasp the problem, the core idea, and the empirical payoff.

### Pattern F1: Novelty-Highlight Architecture (Gray-out Boilerplate)
- Render standard, frozen, or off-the-shelf blocks (Backbone, ViT Encoder, MLP, LayerNorm, standard loss) in **muted light gray** with thin neutral borders.
- Reserve your **primary accent color** strictly for the 1–2 novel components introduced by this paper.
- Pull the novel module out into an **enlarged zoom-in callout box** showing exact tensor shapes (e.g., `$T \times D$`) and the core operation, directly matching the 1–3 numbered equations in Method (Black 2024; Huang).
- Never draw a 25-box wiring diagram where every LayerNorm and Linear layer gets the same visual weight as the contribution.

### Pattern F2: Stepwise Ablation Roadmap Plot (ConvNeXt Fig. 2 style)
- When improving a baseline through a sequence of design steps, plot the progression as an annotated horizontal or vertical bar chart from Baseline → +Step 1 → +Step 2 → Ours.
- Overlay efficiency markers (FLOPs / latency stars) on the bars and show rejected alternatives as hatched/muted bars.
- Turns a dense ablation table into an instant visual narrative of *why each decision earned its place*.

### Pattern F3: Pareto / Efficiency Frontier with Direct Labels
- For accuracy-vs-compute (AP vs. FPS, Acc vs. FLOPs, FID vs. NFE) plots, label each method **directly next to its marker or curve** rather than forcing the reader to bounce between 8 tiny legend entries and colored dots.
- Place a clear directional cue (`Better ↖` or `Better ↗`) in the optimal corner and highlight `Ours` with a distinct marker shape (e.g., star/diamond) and bold accent color.

### Pattern F4: Annotated Qualitative Comparison with Zoom-In Crops
- Never dump raw unannotated grid screenshots.
- Draw color-coded ROI boxes on the full frame and place **2×–4× magnified zoom-in crops** beside or below each method.
- Add minimal callout arrows/markers (e.g., red dashed circle for baseline artifact/miss, teal box for clean recovery) so the viewer sees the exact failure mode immediately.

### Pattern F5: Diagnostic Problem → Solution Teaser (Figure 1)
- Split Figure 1 cleanly into **(a) Observed Failure / Bottleneck** (on real data or an empirical diagnostic curve, as in ResNet Fig. 1) and **(b) Core Conceptual Fix** (L3 level, zero L4 algebra).
- Keep labels to 1–3 words; never paste full sentences inside diagram boxes.

### Pattern F6: Self-Contained Argument Caption Formula
Structure every figure and table caption in three tight beats (Wan 2023; Huang):
1. **Bold 1-line takeaway:** `\textbf{Module A cuts boundary error by 42\% on crowded scenes.}`
2. **Visual key / what is shown:** State axes, units, colors/shading (`Gray = frozen backbone; teal = proposed module; dashed = baseline`).
3. **Where to look & calibrated conclusion:** Direct the reader's eye (`Notice the sharp drop in red boxes on the left...`) using only claim strength allowed by `claims.md`.

### Pattern F7: Do Not Trust Library Defaults (Rougier et al. 2014)
When plotting with Matplotlib / Seaborn:
- Remove top and right spines (`ax.spines[['top', 'right']].set_visible(False)`).
- Use muted, colorblind-safe palettes (Okabe-Ito or muted slate/teal/vermilion), never default neon red/green or rainbow colormaps.
- Match figure font family and print scale (`>= 8 pt` at final column width: ~3.3 in single-column, ~6.8 in double-column) and export vector PDF/SVG.
