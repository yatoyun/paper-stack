# Figure (L2, L3, visual communication)

Design top-venue (CVPR, ICLR, NeurIPS, ICCV, ECCV) figures by generating **10 genuinely distinct visual candidates** (or N when specified) for the researcher to choose from, then refining the chosen design until it communicates its one message at a glance with minimal text.

Read first: `principles/storytelling.md`, `principles/reader-load.md`, `references/table-and-figure-patterns.md`, `references/state-files.md`, `references/hosts.md`.

Before launching anything, open a phase checklist (`references/hosts.md`): Frame, Ground, Generate 10 candidates, Self-critique, Present for pick, Refine & verify.

## Visual principles (top-venue bar)

1. **Understandable without reading prose.** Maximize visual encoding (blocks, spatial layout, icons, thumbnails, color coding, arrows) and strip text to the bone: short 1–3 word labels, never full sentences inside boxes. A reader from outside the subfield should grasp the message in 5–15 seconds.
2. **Restrained, clean simplicity.** Generous whitespace, clear alignment grids, consistent corner radii and arrow weights, zero decorative clutter, zero 3D bevels or heavy drop shadows.
3. **Harmonious, semantic color palette.** Use 2–3 muted, colorblind-friendly accent colors (e.g., slate/teal/amber or Okabe-Ito tones) plus clean neutrals (white, light gray, charcoal). Every color must carry one consistent meaning across the figure (for example: gray = baseline/frozen, blue/teal = proposed component, coral/amber = failure/key signal).
4. **One figure, one message.** Especially for Figure 1 (teaser/overview), carry the central thread from `story-lock.md`: observed problem → key design → effect. Never cram three unrelated stories into one graphic.
5. **Gray out boilerplate; accent ONLY the novel delta.** In architecture diagrams, draw frozen or standard blocks (Backbone, MLP, LayerNorm) in muted light gray and reserve the primary accent color strictly for the 1–2 novel components, paired with an enlarged zoom-in callout (`references/table-and-figure-patterns.md`).
6. **Never trust library defaults; label directly.** Strip top/right plot spines, use colorblind-safe palettes, place curve/method labels directly next to points instead of distant legends (Rougier et al. 2014), and add ROI zoom-in crops with error callouts on qualitative grids.
7. **Take the time; prioritize visual quality.** Use the `figure designers` role at high reasoning effort (`workflows/setup.md`). Do not rush out near-duplicate layouts.

## Non-negotiables (scientific integrity)

- **Invent nothing.** Every component name, symbol, term and number must come from `story-lock.md` (Terms table), `claims.md`, `evidence.md`, or files the researcher provided.
- **Never fabricate experimental outputs or qualitative images.**
  - Quantitative plots (bars, curves, scatter, ablations) must be plotted **programmatically from the actual result files** (Python/Matplotlib/SVG) so numbers cannot drift.
  - Real qualitative examples (input photos, segmentation masks, failure cases) must come from the researcher's own files, or be left as clean labeled image slots (`[IMAGE: real example from ...]`). Never use an AI image generator to synthesize fake experimental results.
  - AI image generation (such as Antigravity's `image-generator` subagent, when available and allowed by `project.md`) is only for conceptual illustrations, icons, schematic teasers, or visual exploration drafts—always clearly labeled as conceptual and verified against the paper's true method.

## Steps

### 1. Frame and ground

1. Identify the target figure (e.g., Figure 1 teaser, method overview, pipeline architecture, ablation plot, qualitative comparison) and the target venue's column width (single-column ~3.3 in vs double-column ~6.8 in).
2. Read `story-lock.md` (especially `## Figure 1`, `## Threads`, `## Terms`), `claims.md`, `evidence.md` and `outline.md` when they exist. If no lock exists, ask only for the minimal grounding needed: the one message this figure must carry, the real components/steps, and any real images or CSVs to include.
3. Write `.paper-stack/figures/<slug>/brief.md` with:
   - the one-sentence message;
   - the exact allowed terms and numbers (with E-IDs / C-IDs);
   - the figure type (conceptual diagram / architecture / quantitative plot / hybrid with real images);
   - the chosen output format:
     - **Vector/code (default, publication-ready):** standalone SVG (convertible to PDF/PNG), TikZ, or Python/Matplotlib script for data plots;
     - **Rendered image exploration (optional, when the host offers `image-generator` and `project.md` permits it):** PNG drafts for visual ideation, followed by vector/code or high-res finalization.

### 2. Generate 10 distinct candidates

Create 10 candidates (default `N = 10`, or whatever count the researcher requested) under `.paper-stack/figures/<slug>/candidates/` (`01_<style>.svg|png|py` through `10_<style>.svg|png|py`).

**Enforce structural diversity—never produce 10 color swaps of one diagram.** Assign each candidate a genuinely different visual grammar, adapted to the figure type:

| # | Layout / visual archetype | Best for |
|---|---------------------------|----------|
| 01 | **Clean left-to-right pipeline** with minimal labeled blocks and tensor/shape icons | Method overview |
| 02 | **Before vs. After / Prior vs. Ours split** (top/bottom or left/right contrast, muted gray vs accent) | Teaser (Figure 1) |
| 03 | **Two-tier problem → solution** (observed failure on top, proposed mechanism below) | Thread-driven Figure 1 |
| 04 | **Macro-to-micro zoom-in** (compact system bar + enlarged callout of the core module) | Architecture with one key module |
| 05 | **Visual-first qualitative hero** (real image thumbnails + minimal overlay arrows/badges) | CV tasks (seg, det, gen, video) |
| 06 | **Modular card / stage grid** (2–3 clean rounded containers separating stages) | Multi-stage training / distillation |
| 07 | **Three-panel narrative strip** (Observation → Key Idea → Result/Plot) | Conference teaser |
| 08 | **Data/representation flow** (showing feature shapes, tokens, masks or distributions visually) | Representation / attention methods |
| 09 | **Compact single-column vertical flow** (designed to fit tightly in one column) | Space-constrained CVPR/ICCV |
| 10 | **Ultra-minimal iconic diagram** (fewest possible boxes, maximum whitespace, bold visual hierarchy) | High-impact conceptual insight |

For quantitative plots, vary chart families and visual encodings across the 10 candidates (e.g., ConvNeXt-style stepwise ablation roadmap with FLOPs stars and hatched rejected options, direct-labeled Pareto efficiency frontier with `Better ↖` cue, small multiples, paired slope/dumbbell plot, delta-from-baseline horizontal bars, annotated ablation waterfall, heatmap, distribution strip + mean CI, dual-panel main + failure bound, compact single-column sparkline table). Follow the patterns in `references/table-and-figure-patterns.md`.

When subagents are available (`references/hosts.md`), fan out batches of fresh workers (kickoff line 1: `Read <skill folder>/references/worker.md before anything else.`), each writing only its own candidate path so candidates stay independent.

### 3. Self-critique before showing

Before presenting the 10 candidates, inspect every rendered file (open SVG/PNG or verify script execution) and fix or flag defects:
- overlapping text, clipped boxes, unreadable font sizes (< 8 pt at print scale), or broken arrows;
- sentences where 1–3 word labels would work;
- colors used without consistent meaning;
- any term violating `story-lock.md`'s Terms table, or any number not in `evidence.md`.

### 4. Present for the researcher's pick

Write `.paper-stack/figures/<slug>/index.md` and present all 10 candidates cleanly in the reply:
- one clickable file link per candidate, with its archetype name, what visual idea it tests, its main strength, and its main tradeoff;
- your top 2 picks with plain reasons, while keeping the final pick entirely the researcher's (the researcher may also request a graft, e.g. "layout of 03 with the contrast panel of 02").

### 5. Refine, verify and log

Once the researcher picks a candidate (or graft):
1. Produce the refined publication-ready version (and clean source script/SVG/TikZ) in `.paper-stack/figures/<slug>/final/` or the path the researcher names.
2. Draft a standalone argument caption following `references/table-and-figure-patterns.md` (Pattern F6: bold 1-line takeaway → visual encoding key → where to look & conclusion calibrated to `claims.md`).
3. Verify every term against `story-lock.md` and every number against `evidence.md` / source CSVs.
4. Record the choice in `.paper-stack/figures/<slug>/selection.md` and log it via `scripts/log_decision.py` (`--phase figure`).
