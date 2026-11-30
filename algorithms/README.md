# Constructive terrain algorithm

The rule-based baseline for the terrain-generation project (subject section 2.1: hand-written rules, no search, no noise, no learning).

- Python version: [`constructive.py`](constructive.py) (standard library only)
- Godot version: [`../constructive.gd`](../constructive.gd) (port) and [`../world.gd`](../world.gd) (3D block viewer)

## 1. Goal and reasoning

The subject describes three stages: a constructive approach (2.1), then an AI approach, either Wave Function Collapse (2.2) or local search (2.3). This is stage 2.1.

We target a **3D block world (Minecraft-style)** and not the 2D platformer of the subject. The level is a **grid of heights, 64 x 64 cells, each an integer from 0 to 40**. A cell's height is later turned into a column of blocks.

Each cell also gets a class from its height:

| Height `h` | Class |
|---|---|
| `h <= 12` | water |
| `h >= 28` | mountain |
| otherwise | land |

The baseline is **deliberately plain**. The rules are local and were not tuned to make pretty maps. That keeps it a weak reference point, so the later search-based generation (hill climbing, simulated annealing, genetic algorithm) has something clear to improve on, measured with the same evaluation function.

## 2. The algorithm

The grid is filled **one cell at a time, row by row, left to right**. Each cell is placed once and sees only the cells already placed: the one **to its left** and the one **above it**. There is no search and no noise.

```
        above
          |
left --> [ this cell ]
```

The first cell has no neighbours. The first row has only a left neighbour. The first column has only an above neighbour.

Let `V` be the heights of the placed neighbours and `s` the maximum allowed step between neighbours (default `s = 2`).

1. **Start cell.** If `V` is empty, pick a random height in `[SEA - 4, MOUNTAIN]` = `[8, 28]`.
2. **Legal range.** `lo = max(0, max(V) - s)` and `hi = min(40, min(V) + s)`. Any height in this range keeps the slope within `s` of every placed neighbour.
3. **Target.** Take the mean of `V`, round it, and add a random drift of -1, 0 or +1.
4. **Pull toward the middle.** With probability 8%, shift the target by one unit toward `MID = 18`. The direction is decided by comparing `MID` with the mean of `V`: +1 if the mean is below 18, -1 if above, 0 if equal.
5. **Clamp.** Force the target into `[lo, hi]` and store it.

```python
for z in range(size):
    for x in range(size):
        near = ([grid[z][x-1]] if x else []) + ([grid[z-1][x]] if z else [])
        if not near:
            grid[z][x] = rng.randint(SEA - 4, MOUNTAIN); continue
        lo = max(0, max(near) - max_step)
        hi = min(MAX_H, min(near) + max_step)
        mean = sum(near) / len(near)
        target = round(mean) + rng.randint(-1, 1)
        if rng.random() < 0.08:
            target += (MID > mean) - (MID < mean)
        grid[z][x] = max(lo, min(hi, target))
```

### Worked examples (`s = 2`)

| Left | Above | `lo` | `hi` | Mean | Notes |
|---|---|---|---|---|---|
| 15 | 17 | 15 | 17 | 16 | Legal heights are 15, 16, 17. With a +1 drift the target is 17 |
| 10 | 14 | 12 | 12 | 12 | The range is one value, so the height is forced to 12 |

### Why a legal range always exists

Call the left cell `L`, the cell above `A`, and the diagonal cell (above-left) `D`. `L` and `A` are each within `s` of `D`, so they differ by at most `2s`. For two neighbours:

```
hi - lo = (min + s) - (max - s) = 2s - |L - A|  >= 0
```

When the neighbours are equal the range is widest (`2s + 1` values). When they are `2s` apart it shrinks to a single value. It never becomes empty, so the step rule holds on every map.

## 3. Questions and answers

### Why use the average if step 2 already gives a range?

The range only says what is **allowed**. It does not choose a value. Step 3 is the rule that picks one:

- Step 2 is a hard constraint (safety: the slope can never exceed `s`).
- Step 3 is a style preference (look: smooth, rolling terrain).

For two neighbours the middle of the legal range is `(lo + hi) / 2 = (max + min) / 2`, which is exactly their mean. For one neighbour the range is `[V - s, V + s]` and its middle is `V`. So step 3 means "start from the middle of the allowed range, then wiggle by one".

Picking uniformly at random inside the range would also be legal, but the terrain would be jagged: each cell could jump up to `s` away from its neighbours. Starting from the middle with a drift of at most 1 keeps neighbouring heights close, so the typical step is about 1 even though the allowed step is 2. The average is always inside the range. The drift can push the target slightly outside it, which is why step 5 clamps.

### What is the drift (the -1/0/+1 nudge) for?

Variety. Without it, every cell would be exactly the mean of its neighbours and the terrain would flatten into smooth plateaus with almost no hills or dips. It is deliberately small so the terrain stays smooth. If it were larger, the terrain would turn jagged.

### What does step 4 do, and why only 8% of the time?

"Move one step toward 18" means: when the neighbours' mean is below 18, add 1 to the target. When it is above 18, subtract 1. When it is exactly 18, change nothing. (The code compares `MID` with the **mean of the neighbours**, not with the target.)

**Why it is needed:** every cell is built from its neighbours, so errors pile up like a random walk. Nothing in steps 1 to 3 says "stay near the middle". A stretch of cells that drifts upward makes the cells after it follow it, and over 64 x 64 cells the terrain can wander to the limits of 0 or 40. The result would be an almost all-water or almost all-mountain map. Step 4 is a weak pull that counteracts that drift.

**Why only 8%:** if it happened on every cell, the pull would be strong, everything would hover around 18, and the map would be flat land with no water or mountains. At 8% the average push is about 0.08 of a unit per cell, enough to stop the terrain wandering away but small enough that hills, lakes and mountains still form. The 8% is a tuning value chosen by the authors, not derived from theory. A higher value gives flatter maps, a lower value gives more extreme ones.

### What is the seed?

The number that starts the random number generator. Every random choice (start height, drift, the 8% pull) comes from that generator, so the **same seed always gives the same map**. Seed 1 gives the 25%-water map, seed 1337 (the default) gives a map with 35% mountain, and different seeds give different maps. Noting the seed of a map you like lets you regenerate it later.

## 4. Results

Measured on seeds 1 to 10 with `s = 2` (reproduced by running `constructive.py`):

| Share of map | Min | Mean | Max |
|---|---|---|---|
| Water | 0% | 6.5% | 25% |
| Land | 75% | 93% | 100% |
| Mountain | 0% | 0.5% | 4.5% |

- **The step rule always holds:** the largest height difference between neighbours was 2 on all 10 maps.
- **The proportions are not controlled.** Seed 1337 gives 0.1% water and 35% mountain, while seeds 5 to 10 give between 95% and 100% land.
- **Lakes are ragged.** Where water appears, its edges are jagged and scattered with isolated cells, because each cell sees only two neighbours and no rule smooths them.

## 5. Limits

The rules are local. They cannot:

- impose a global share of water, land and mountain;
- guarantee a flat, dry start area;
- avoid isolated water cells.

Information also flows one way, from the top-left corner to the bottom-right, which probably causes the diagonal gradient visible in the generated images.

## 6. Running it

Python (standard library only; run from this folder):

```bash
python constructive.py                       # writes output/constructive.png and output/constructive.json
python constructive.py --seed 7 --max-step 1
```

Options: `--size` (default 64), `--max-step` (default 2), `--seed` (default 1337), `--out` (default `output/constructive.png`). The PNG is coloured by class and shaded by height, and the JSON is the raw height grid.

Godot: open `project.godot` in the repository root. `constructive.gd` regenerates the same kind of grid, and `world.gd` draws it as columns of blocks.

**Note:** the Python and Godot versions use different random number generators, and Python's `round()` rounds halves to the nearest even number while Godot's `roundi()` rounds them away from zero. The same seed is therefore **not** expected to give the same map in both. Do not compare maps across the two for a given seed.

## 7. From the 2D map to a 3D terrain

A heightmap is already a 3D terrain: each cell holds a height, which becomes a stack of blocks.

1. **Columns.** For a cell with height `h`, fill blocks from the bottom up to `h`: stone at the bottom, a few layers of dirt, then a grass top. Use sand at the water's edge and snow on mountains (`h >= 28`).
2. **Water.** Treat `SEA = 12` as sea level and fill the empty blocks between `h + 1` and 12 with water.
3. **Viewer.** `world.gd` currently draws each cell as a column, with a top face at its height and side faces down to each lower neighbour. Cells outside the grid count as height 0 (sea floor). The existing Perlin world in the Godot project streams 16 x 16 chunks and could be fed from this height grid: the 64 x 64 map is 4 x 4 chunks, and the sea level there would be set to 12.
4. **A heightmap has no caves or overhangs** (one top per column). To get true 3D features, carve caves with the cellular-automaton prototype ([`ca_heatmap.py`](ca_heatmap.py)), keeping a ceiling of a few blocks.
5. **Walkability.** With `s = 2` neighbouring columns can differ by two blocks, which is a cliff in a block game. Use `--max-step 1` if the terrain must be walkable by stepping up one block.

## 8. Generating terrain continuously near the edge (idea)

The scan-order algorithm uses neighbours that must already exist. To keep generating as the camera approaches an edge:

1. Store heights per chunk, e.g. `heights[(cx, cz)]`, instead of one fixed 64 x 64 grid.
2. When the camera gets within a few chunks of a missing chunk, generate it by running the same rule over its cells. The border cells of the adjacent chunks that already exist play the role of "already placed neighbours", so the new terrain joins the old one and the step rule still holds.
3. To grow to the left or upward, run the rule mirrored (look at the right and below neighbours). The rule is symmetric. A chunk with no neighbours yet starts from a random height.
4. Cache what is generated so a chunk never changes once it exists.

**Catch:** the result depends on the order in which chunks are generated, so the same seed gives a different world depending on which direction the player explores first. A noise function does not have this problem, since it computes any point independently. A simple fallback is to tile or mirror the image, which repeats visibly.

## 9. Next step: local search (section 2.3)

A whole map becomes one candidate in a search space. A neighbour of a map is the same map with one column changed by +/-1, visited in random order. A smooth evaluation function from 0 to 1 will score:

- target proportions of water, land and mountain;
- regularity;
- absence of isolated water cells;
- a flat start area.

Hill climbing, simulated annealing and a genetic algorithm will be compared with this constructive baseline on the same evaluation function. The evaluation function avoids hard "score 0 if violated" rules, because they would make all neighbours score equally and block the search. Writing the function stays manual, so this is optimisation and not learning.

## Reference

M. Guzdial, *UofA Game AI - PCG SBPCG* (video course, 2020).
