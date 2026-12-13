# Contribution: Yassine (GitHub `Yassuiine`)

Name and surname: Yassine _<surname to fill in>_. Pair: Ilias Reguig (`iliasreg`).
Project: procedural 3D block terrain in Godot 4, comparing generators (constructive,
search-based, Wave Function Collapse).

My part: the **smoothing rules of the constructive generator**, and the whole **Wave Function
Collapse generator** with its integration in the comparison. Ilias wrote the first constructive
baseline, the Godot viewer, and the search algorithms (hill climbing, genetic) with the fitness
function; I use his fitness to score WFC.

**AI assistance (required by the course):** I used Claude Code (an AI coding assistant) while
building the WFC generator and its viewer integration, and to draft this document. I have to
be able to explain every line of it at the defence; the algorithm is explained below.

## 1. Constructive generator: rules that make the terrain smoother

Ilias's first version filled the grid cell by cell with a random drift of -1, 0 or +1. It gave
jagged ground, hundreds of single-cell spikes and almost no mountains. I added the rules below
(commits `47729c6`, `4512cb4`; Python in `algorithms/constructive.py`, same logic in
`constructive.gd`).

**Ground**

| Rule | Value | Effect |
|---|---|---|
| Calm drift: the random change is 0 with this chance, else -1/+1 | `FLAT_P` 0.8 | long flat stretches instead of constant wobble |
| Copy a neighbour: the cell copies its left or top cell with this chance | `COPY_P` 0.6 | flat patches |
| Small step on low ground: neighbours differ by at most 1 below height 22 | `LAND_STEP` 1, `HIGH` 22 | gentle plains, steeper steps kept for mountains |
| Plane prediction: continue the slope from the left, top and diagonal cells | - | slopes keep going instead of zig-zagging |
| Light blur, 2 passes, kernel (2 x self + 4 neighbours) / 6 | `SMOOTH_PASSES` 2 | removes remaining roughness; keeps the step rule |
| Spike and pit removal: a cell above (below) all 4 neighbours takes the highest (lowest) | 2 passes | no single-cell towers or holes |

**Mountains**

| Rule | Value | Effect |
|---|---|---|
| Plan a few peaks (2 by default), apart from each other and from the edge | `PEAK_MIN` 34 | mountains have a purpose |
| Guide height: a cone around each peak falling 1.5 blocks per cell of distance; cells above height 22 are pulled up toward it | `PEAK_SLOPE` 1.5, `GUIDE_K` 0.5 | a real slope up to each summit |
| Orphan mountains: a mountain region (height >= 28) with no planned peak within 4 cells is lowered to 27 | `PEAK_RADIUS` 4 | no random lumps |

Measured on seeds 1 to 100 (64 x 64, `max_step` 2, project fitness from `search.py`):

| Version | fitness | smooth term | avg neighbour step | spikes per map | mountain share |
|---|---|---|---|---|---|
| Ilias's first baseline | 0.635 | 0.522 | 0.92 | 395.7 | 2% |
| + ground and mountain rules (`47729c6`) | 0.691 | 0.636 | 0.57 | 1.0 | 13% |
| + blur and calmer drift (`4512cb4`, current) | 0.717 | 0.691 | 0.45 | 0.2 | 13% |

## 2. Wave Function Collapse (`algorithms/wfc.py`, `wfc.gd`)

### The algorithm

```
every cell starts with all 8 tiles possible
repeat until every cell has one tile:
    OBSERVE    take an undecided cell with the fewest possible tiles
    COLLAPSE   choose one of its tiles at random, by weight
    PROPAGATE  remove from its neighbours the tiles the adjacency rule no longer allows;
               repeat outward while something changes;
               a cell with no tile left is a contradiction: restart
```

### How it was adapted to terrain

- **Tiles are height levels, not pictures.** Eight tiles from low to high:

  | tile | deep | water | shore | plain | meadow | hill | mountain | peak |
  |---|---|---|---|---|---|---|---|---|
  | base height | 4 | 8 | 13 | 15 | 17 | 21 | 28 | 35 |
  | weight | 1.0 | 2.0 | 2.0 | 4.0 | 3.0 | 2.0 | 1.5 | 0.8 |

  The weights set how much of the map each tile should take. The land levels (shore to hill)
  are only 2 blocks apart so land stays gentle.
- **Adjacency rule (`COMPAT`):** two neighbours must hold the **same tile or tiles one level
  apart** (deep next to water, water next to shore ... mountain next to peak). This forces
  every border to climb through the levels: no mountain can touch the sea.
- **Entropy rule:** the entropy of a cell is the **number of tiles still possible** (2 to 8).
  The cell with the fewest is collapsed first, with a random choice among ties. It is kept in
  buckets by count, so each step is cheap. A cell with one tile left is already decided by
  propagation.
- **Weighted choice with two additions to plain WFC:**
  - *Same-tile bonus:* the weight of a tile is multiplied by `SAME_BONUS` (10) for every
    decided neighbour that already holds it. This grows large regions instead of noise.
  - *Balance factor:* the weight is also multiplied by `(share x cells_done + 1) / (times_used + 1)`:
    a tile already over its target share becomes rarer, one under it more common. This stops
    one terrain type taking the map and keeps water, land and mountains present.
- **From tiles to a terrain:**
  1. base height per tile;
  2. `SMOOTH_PASSES` (5) blur passes with the constructive kernel (2 x self + 4 neighbours) / 6;
  3. spike and pit removal (2 passes);
  4. **step rule**: lower any cell more than `max_step` above its lowest neighbour, repeated
     until nothing changes (heights only go down, so it always ends). After this no two
     neighbours differ by more than `max_step`.
- **Water:** every cell at or below sea level (12) is rock seabed; the viewer draws one flat
  transparent water surface above it, so the sea keeps its depth but looks flat.
- **Contradictions:** with this adjacency rule none occurred in 2700 test runs; the restart
  loop is kept as a safeguard.

### What each parameter controls

Values below are means over 100 seeds from the ablation study (see
`WFC_ABLATION_STUDY.md`). Reference = the values in the code. "fitness" is Ilias's score
(0 to 1).

| Parameter | Reference | What it does | Lower / off | Higher |
|---|---|---|---|---|
| `SAME_BONUS` | 10 | how strongly a tile copies its neighbours | 1 (off): fitness 0.677, regions of 3 cells (noise), 2% mountain; 3: 0.694, 9 cells | 30: 0.647, regions of 35 cells but 27% mountain; 100: 0.584, 46% water, 17% land |
| tile weights | table above | share of each terrain type | all equal: fitness 0.538, 48% water, 8% land, 44% mountain | expected (not measured one by one): more weight on `plain` / `meadow` gives more land, on `water` more sea, on `mountain`/`peak` more mountains |
| balance factor | on | keeps tile shares near the weights | off: fitness 0.643, only 5.5 of 8 tiles used, large swings between maps | - |
| `SMOOTH_PASSES` | 5 | softness of borders | 0: avg step 0.85, 25 spikes per map; 2: 0.74 | 10: avg step 0.51, fitness 0.742, relief kept (5.9) |
| `max_step` | 2 | steepest neighbour step allowed | 1: smoothest (fitness 0.729) but only 2% mountain | 3: 0.691, jumps of 3 appear (2% of borders) |
| adjacency range | 1 level | steepness of the raw terrain | 0: one tile for the whole map | 2 levels: avg raw step 2.1 and 11 spikes; no rule: 4.4 |
| spike removal | on | cosmetic: single towers and holes | off: 9.8 spikes per map instead of 2.5, same fitness | - |
| `max_step`-rule | on | the slope guarantee | off: jumps of 4 and more, 2% cliffs | - |

How to tune to taste: for a **wilder** map raise the weights of `hill`, `mountain`, `peak`,
lower `SMOOTH_PASSES`, use `max_step` 3. For a **calmer** map raise `plain`/`meadow`, use
`max_step` 1 and 8 to 10 blur passes. For **bigger biomes** raise `SAME_BONUS` to 10 to 20; at 30 and above
the mix breaks.

### Integration in the project

- **Scoring:** WFC is scored with Ilias's fitness over the same 10 seeds
  (`search.py --add-wfc`): mean 0.739, against 0.730 for the constructive baseline, 0.886 for
  hill climbing, 0.870 for the genetic algorithm. It beats the constructive baseline on 5 of 10
  seeds, and is weakest on smoothness (0.63) and the flat spawn area (0.56).
- **Viewer:** WFC is selectable with key `5` (Godot port with `9`), with its stats panel and a
  dashed baseline on the chart; the **play button replays the collapse**: 40 frames where each
  undecided cell shows the mean height of its remaining tiles, from a blurry average to the
  final terrain. Number keys use physical key codes so they work on AZERTY keyboards.
- **Godot port:** `wfc.gd` is a GDScript version of the same generator (without the replay).

## 3. What I would do with more time

- Let WFC take the fitness into account (for example reject the maps below a threshold, or
  re-weight tiles from the score): the generator now ignores the fitness terms where it is
  weakest (spawn area, smoothness).
- Add a spawn constraint: force the centre 8 x 8 block to plain tiles before the run.
- Hybrid: use a WFC map as the starting point of the hill-climbing search.
- Test the Godot viewer changes (replay, keys) more: the AI assistant could not run Godot in its
  environment, so they were only checked by running the project by hand.
