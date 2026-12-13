# Ablation study of our Wave Function Collapse terrain generator

Separate from the contribution document. Every number below comes from a real run of
[`algorithms/wfc_study.py`](../algorithms/wfc_study.py); the raw results are in
[`data/wfc_study.json`](../data/wfc_study.json).

```bash
cd algorithms
python wfc_study.py --seeds 100 --figures     # about 100 s on 8 cores
```

## 1. Goal

Understand **why** our WFC generator produces the terrain it does. The method is the
experimental one: the way to learn what a part does is to remove it, replace it or change it
and look at what moves. The study answers, with measurements:

1. What does the **entropy function** (the choice of the next cell to collapse) contribute?
2. What does the **adjacency rule** contribute, and how strict should it be?
3. What do our own **additions** to plain WFC contribute (tile weights, same-tile bonus,
   balance factor)?
4. What does each step of the **post-processing** (blur, spike removal, step rule) contribute?
5. What does each **parameter** do over a range of values?

## 2. Wave Function Collapse in brief

WFC fills a grid with tiles so that every pair of neighbours is allowed by an adjacency rule.

```
every cell starts with ALL tiles possible
repeat until every cell has one tile:
    1. OBSERVE   pick the undecided cell with the lowest entropy (the fewest / most predictable options)
    2. COLLAPSE  choose one of its remaining tiles at random (by weight)
    3. PROPAGATE remove from the neighbours every tile the adjacency rule now forbids,
                 and keep going outward while something changes
                 if a cell has no tile left: contradiction, start again
```

Three ideas carry the algorithm: the **entropy** decides the order, the **adjacency rule**
decides what may touch, and **propagation** makes each choice constrain the next ones.

## 3. Our modified WFC

The tiles are eight terrain levels (`deep, water, shore, plain, meadow, hill, mountain, peak`)
with base heights 4, 8, 13, 15, 17, 21, 28, 35 and weights 1, 2, 2, 4, 3, 2, 1.5, 0.8 (the
weights set the wanted share of each tile). The grid is 64 x 64. What differs from the classic
algorithm:

| Part | Classic WFC | Ours (`wfc.py`) |
|---|---|---|
| Entropy | Shannon entropy of the tile weights | **number of tiles still possible** (random choice among the minima, kept in buckets) |
| Adjacency | table learnt from an example or written per tile pair | **same tile or one level apart** (`r = 1`) |
| Collapse choice | weighted random | weighted random, times **`SAME_BONUS` (10) per decided neighbour with the same tile**, times a **balance factor** that pulls each tile toward its target share |
| Output | the tile grid | tile base heights, then **5 blur passes**, **spike/pit removal**, and a **step rule** (no cell more than `max_step` above its lowest neighbour) |

## 4. Approach

- **One factor at a time.** Every experiment changes one thing from the reference
  configuration (the real `wfc.py`) and leaves the rest alone. Interactions between factors are
  not tested (see limits).
- **Same seeds.** Each configuration is run on seeds 1 to 100, 64 x 64 maps. The random
  generator is seeded with the same value for every configuration, so they are compared on the same seeds.
- **Replace, do not remove, the core.** Entropy and propagation cannot be removed, so entropy
  is *replaced* (Shannon, random, scanline, inverted) and the adjacency rule is *relaxed or
  tightened*, down to "no rule at all" (the propagation step then does nothing).
- **Reference check.** The study runs a switchable copy of the generator. It checks that its
  height pipeline gives exactly the same terrain as `wfc.py` on the same tile grids, and over
  100 seeds the reference scores 0.719 against 0.717 for `wfc.generate()` itself (same
  algorithm, different random stream).
- **Measures.** Mean over 100 seeds (the standard deviation is in the JSON and the figure):
  - `fitness`: the project's score from `search.py`, 0 to 1 (mix 0.3, smooth 0.4, no isolated
    cells 0.15, flat spawn 0.15), and its four terms;
  - `avg step`: mean height difference between neighbours; `max jump`: largest difference;
  - `spikes`: cells higher or lower than all four neighbours;
  - `patch`: mean size of the connected regions of one tile (large = coherent landscape);
  - `tile-mix error`: distance between the tiles used and the wanted shares (0 = as wanted);
  - `water / land / mountain` shares, `relief` (standard deviation of the heights),
    contradictions (restarts), run time.
  - "raw" fitness is the score of the tile base heights before any post-processing.

## 5. Results

Reference: fitness **0.719** (std 0.041), average step 0.61, patch 19.5 cells, tile-mix error
0.12, shares water 21% / land 72% / mountain 7%. The target mix is 30 / 55 / 15.
**No run, in any configuration, ever hit a contradiction** (0 restarts in 2700 runs).

### 5.1 Entropy function ([figure](img/study_entropy.png))

| Entropy | fitness | avg step | patch | tile-mix error | water/land/mountain |
|---|---|---|---|---|---|
| **fewest options (ours)** | **0.719** | 0.61 | 19.5 | 0.12 | 21 / 72 / 7 % |
| Shannon (weighted) | 0.666 | 0.74 | 19.5 | 0.37 | 9 / 64 / 27 % |
| random cell | 0.653 | 0.78 | 4.4 | 0.19 | 12 / 88 / 0 % |
| most options first | 0.646 | 0.77 | 3.1 | 0.21 | 9 / 91 / 0 % |
| scanline (row by row) | 0.748 | 0.46 | 36.3 | 0.19 | 16 / 80 / 4 % |

- **The order is what makes patches.** Collapsing the most constrained cell first, whether by
  count or by Shannon entropy, gives regions of about 19 to 20 cells. Random order or the
  inverted order gives 3 to 4 cells, i.e. noise, and almost no mountains (0%): the same rule and
  weights, but cells are decided before their neighbours have shaped their options.
- **Shannon is as coherent but unbalanced.** Same patch size as the count, but the mix is
  much worse (27% mountain, 9% water) and the scores vary more (std 0.064 against 0.041).
  A possible reason is that weighted Shannon entropy favours cells whose options are dominated
  by one heavy tile, which this study did not test. Our count-based choice is a good fit
  for our eight ordered tiles.
- **Scanline scores higher (0.748) but the map is wrong in a way the score cannot see.** The
  figure shows diagonal streaks: a fixed direction leaves a visible imprint. The fitness has no
  term for direction, so it prefers it. This is a limit of the metric, not a merit of scanline.

### 5.2 Adjacency rule ([figure](img/study_adjacency.png))

| Rule | fitness | raw avg step | tiles used | patch | spikes | water/land/mountain |
|---|---|---|---|---|---|---|
| same tile only (r = 0) | 0.810 | 0.00 | 1.0 | 4096 | 0 | one tile per map |
| **+-1 level (ours)** | **0.719** | **1.14** | 8.0 | 19.5 | 2.5 | 21 / 72 / 7 % |
| +-2 levels | 0.675 | 2.12 | 8.0 | 11.4 | 11.0 | 28 / 69 / 3 % |
| +-3 levels | 0.663 | 2.79 | 8.0 | 8.1 | 17.0 | 24 / 75 / 1 % |
| no rule (r = 7) | 0.638 | 4.43 | 8.0 | 4.5 | 19.1 | 5 / 95 / 0 % |

- **The rule sets how steep the raw terrain can be.** The raw (before post-processing)
  average step grows 1.14, 2.12, 2.79, 4.43 as the rule loosens, and the finished map's
  quality falls with it, 0.719 to 0.638, because post-processing has more to repair.
- **With no rule WFC is just a weighted random fill**: patch size 4.5, no mountains.
- **`r = 0` is the highest score and the worst terrain.** The first collapsed tile spreads
  through propagation to the whole map: one tile per map (1.0 tile used in all 100 runs), a
  perfectly flat world. It scores 0.81 because the fitness rewards flatness (smooth 1.00,
  spawn 0.84) and only its mix term (0.45) objects. This is a real flaw of our fitness
  function, found by this study: it can be gamed by a flat map.
- `r = 1` is the loosest rule that keeps the raw step near 1 while still using all eight tiles.

### 5.3 Our additions to the tile choice ([figure](img/study_choice.png))

| Variant | fitness | patch | tile-mix error | tiles used | water/land/mountain |
|---|---|---|---|---|---|
| **reference** (weights, bonus 10, balance) | **0.719** | 19.5 | 0.12 | 8.0 | 21 / 72 / 7 % |
| uniform weights | 0.538 | 29.1 | 0.75 | 6.3 | 48 / 8 / 44 % |
| no balance factor | 0.643 | 27.9 | 0.59 | 5.5 | 38 / 39 / 23 % |
| no weights, bonus or balance | 0.584 | 4.2 | 0.55 | 7.1 | 45 / 29 / 26 % |

Same-tile bonus (`SAME_BONUS`), everything else as in the reference:

| bonus | 1 (off) | 3 | 5 | **10** | 20 | 30 | 100 |
|---|---|---|---|---|---|---|---|
| fitness | 0.677 | 0.694 | 0.707 | **0.719** | 0.696 | 0.647 | 0.584 |
| patch size | 3.1 | 8.6 | 12.4 | 19.5 | 28.6 | 35.3 | 43.9 |
| tile-mix error | 0.13 | 0.11 | 0.11 | 0.12 | 0.22 | 0.36 | 0.68 |
| mountain share | 2% | 3% | 4% | 7% | 19% | 27% | 38% |

- **The weights are the most important single choice.** Setting them equal is the worst
  change in the whole study (0.719 to 0.538): the map becomes 48% water and 44% mountain, with
  8% land. The weights are what encode the wanted mix.
- **The balance factor stops one tile taking over.** Without it the mix error jumps from 0.12 to
  0.59 and only 5.5 of 8 tiles appear on average. The score varies most (std 0.097).
- **The same-tile bonus trades noise against lumps.** Patch size rises steadily with the
  bonus (3 to 44 cells). The mix stays right up to 10, then breaks: at 30 the map has 27%
  mountain and 29% water, at 100 it is 46% water and 17% land. The fitness peaks at 10 among
  the values tried (3, 5, 10, 20, 30, 100), so 10 is a good value, though the optimum between 5
  and 20 was not resolved more finely.
- Weights, bonus and balance work together: removing all three (0.584) is nearly as bad as the
  worst single removal, and the patch size falls back to noise (4.2).

### 5.4 Post-processing ([figure](img/study_post.png))

| Variant | fitness | smooth term | avg step | max jump | cliffs | spikes | relief |
|---|---|---|---|---|---|---|---|
| **reference** (5 passes, spikes, step rule, max_step 2) | **0.719** | 0.62 | 0.61 | 2.0 | 0% | 2.5 | 5.90 |
| none at all | 0.566 | 0.27 | 1.14 | 7.0 | 16.6% | 24.7 | 6.58 |
| 0 blur passes | 0.681 | 0.54 | 0.85 | 2.0 | 0% | 25.1 | 5.64 |
| 1 / 2 passes | 0.686 / 0.696 | 0.56 / 0.57 | 0.80 / 0.74 | 2.0 | 0% | 18.1 / 11.4 | 5.70 / 5.84 |
| 10 blur passes | 0.742 | 0.66 | 0.51 | 2.0 | 0% | 0.3 | 5.88 |
| no spike removal | 0.719 | 0.62 | 0.61 | 2.0 | 0% | 9.8 | 5.90 |
| no step rule | 0.693 | 0.55 | 0.62 | 4.3 | 2.1% | 0.0 | 6.12 |
| max_step 1 | 0.729 | 0.66 | 0.52 | 1.0 | 0% | 8.9 | 5.12 |
| max_step 3 | 0.691 | 0.55 | 0.62 | 3.0 | 2.2% | 0.1 | 6.10 |

- **Post-processing is worth +0.153 fitness.** Without it, the raw tile heights have cliffs on
  16.6% of the neighbour pairs and jumps of up to 7 blocks; the smooth term falls from 0.62 to
  0.27. Only the *combination* gives the reference result.
- **The step rule is the one that guarantees the slope.** With it, no jump exceeds `max_step`
  by construction (the mean largest jump is 2.0 for `max_step` 2, 1.0 for 1, 3.0 for 3). Without it,
  jumps of 4.3 on average and 2.1% cliffs remain, even after five blurs.
- **The blur reduces the average step steadily** (0.85, 0.80, 0.74, 0.61, 0.51 for 0, 1, 2, 5,
  10 passes) and the fitness rises with it (0.681 to 0.742). It does not flatten the map:
  the relief (height spread) stays at 5.6 to 5.9 from 0 to 10 passes, because the blur only
  rounds the tile borders, and the mountains stay (shares 4% to 8%).
- **Spike removal does not change the score (0.719 either way) but removes 7 of the 10
  single-cell spikes per map** (9.8 to 2.5). It is cosmetic for the fitness and visible in 3D.
- **`max_step` is a direct slope control.** 1 gives gentler land (fitness 0.729) at the price
  of mountains: only 2% of the map, against 7% with 2 and 8% with 3 (peaks of 35 blocks need
  slopes of at least 2 to be reached from the plains). The fitness prefers the smoother map even
  though its mix is worse: another sign that the score favours smooth over varied terrain.

## 6. Conclusions

1. **The three core parts each do a different job.** Entropy (or any most-constrained-first
   order) makes *patches*; the adjacency rule limits *how steep* the raw terrain is; weights and
   balance fix *what fraction* of the map each terrain type takes. Breaking any of the three
   lowers the score and damages the property it controls (patch size, steepness, mix). The one
   exception, the scanline order, scores higher but adds a visible directional artefact.
2. **Two additions, the weights and the balance factor, matter more than the classic parts.**
   Uniform weights are the worst single change. Classic WFC leaves the tile mix to the
   example; in a generator with no example, the weights must say it.
3. **Our post-processing is necessary, not decorative.** WFC at tile level gives terraces and
   cliffs; the step rule is the only piece that makes the slope guarantee true.
4. **Each parameter has a working range.** `SAME_BONUS` 5 to 10 keeps the mix (20 and above
   starts to unbalance it); more blur passes always smooth more (the fitness does not
   penalise it, and relief is kept); `max_step` trades smoothness against mountains
   (1 loses them, 2 and 3 keep them).
5. **The fitness function has holes.** A flat one-tile map scores best of all (0.81); a scanline
   order with diagonal streaks beats the reference. Any future comparison should read the
   fitness with the mix term, the patch size and the pictures next to it, not alone.
6. **Contradictions never occurred.** With one-level adjacency and any of the tested
   settings, propagation never emptied a cell, so no restart logic was exercised.

## 7. Limits

- One factor at a time: interactions (for example the bonus together with a looser adjacency
  rule) were not tested.
- 100 seeds, one map size (64 x 64), one tile set. Nothing here says how the results scale.
- Single numbers hide spread: several differences are small against the standard deviation
  (about 0.04). The JSON stores per-seed fitness; the console output also shows in how many of
  the 100 seeds a variant beat the reference.
- The fitness is the project's own and favours flat, smooth maps, as sections 5.2 and 5.1
  show. It is a measure of the stated goals, not of beauty.
- The explanations marked "a possible reason" are hypotheses; they were not tested.
