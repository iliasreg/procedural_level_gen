"""Wave Function Collapse terrain (simple tiled model).

Every cell starts with all 8 terrain tiles possible. Adjacency rule: two neighbouring cells
must hold the same tile or tiles one level apart (deep water next to water, water next to
shore, ... mountain next to peak). Then, until every cell is decided:

1. Observe: pick an undecided cell with the fewest possible tiles (lowest entropy).
2. Collapse: choose one of its tiles at random, by weight. A tile already held by a decided
   neighbour gets a bonus, so regions grow into large patches instead of noise.
3. Propagate: remove from the neighbours every tile that no longer fits, and repeat
   outward while something changes. If a cell runs out of tiles, restart (contradiction).

Tiles become heights: each tile has a base height (land levels only 2 blocks apart), blur
passes soften the borders, single-cell spikes and pits are removed, and a last pass lowers
any cell that is more than max_step above a neighbour. Cells at or below sea level are the
sea floor; the Godot viewer draws them as rock under a flat water surface.

    python wfc.py                          # writes output/wfc.png and .json
    python wfc.py --seed 7 --max-step 1
"""
import argparse
import json
import os
import random

from constructive import MAX_H, stats, write_png

#            name       base height  weight
TILES = [("deep",      4,  1.0),
         ("water",     8,  2.0),
         ("shore",    13,  2.0),
         ("plain",    15,  4.0),
         ("meadow",   17,  3.0),
         ("hill",     21,  2.0),
         ("mountain", 28,  1.5),
         ("peak",     35,  0.8)]
N = len(TILES)
ALL = (1 << N) - 1
SAME_BONUS = 10.0      # weight multiplier for each decided neighbour holding the same tile
SMOOTH_PASSES = 5     # blur passes on the heights
FRAME_EVERY = 25      # collapses between two frames of a recorded run
SHARE = [w / sum(t[2] for t in TILES) for _, _, w in TILES]   # target share of each tile
# COMPAT[t]: bit mask of the tiles allowed next to tile t (itself and the levels just around it)
COMPAT = [sum(1 << u for u in (t - 1, t, t + 1) if 0 <= u < N) for t in range(N)]


def tiles_of(mask):
    return [t for t in range(N) if mask >> t & 1]


def neighbours(size, x, z):
    return [(a, b) for a, b in ((x - 1, z), (x + 1, z), (x, z - 1), (x, z + 1))
            if 0 <= a < size and 0 <= b < size]


def collapse(size, rng, frames=None):
    """Runs WFC once. Returns the tile grid, or None on a contradiction. If a list is given as
    `frames`, a copy of the wave (the tiles still possible per cell) is appended to it every
    few collapses, to replay the run."""
    wave = [[ALL] * size for _ in range(size)]
    # Buckets by number of possible tiles. An undecided cell always has an entry in the bucket of
    # its current count; older entries go stale and are skipped when taken out.
    buckets = {n: [] for n in range(2, N + 1)}
    buckets[N] = [(x, z) for z in range(size) for x in range(size)]
    used, done = [0] * N, 0   # tiles chosen so far (cells forced by propagation are not counted)
    while True:
        # 1. observe: a random cell among those with the fewest options
        cell = None
        for n in range(2, N + 1):
            b = buckets[n]
            while b:
                i = rng.randrange(len(b))
                b[i], b[-1] = b[-1], b[i]
                x, z = b.pop()
                if bin(wave[z][x]).count("1") == n:
                    cell = (x, z)
                    break
            if cell:
                break
        if cell is None:   # every cell is down to one tile
            break
        x, z = cell
        # 2. collapse: weighted choice, with a bonus for tiles already next to this cell
        options = tiles_of(wave[z][x])
        near = [wave[b][a] for a, b in neighbours(size, x, z)]
        weights = []
        for t in options:
            # balance: a tile already over its share of the map gets rarer, one under it more common
            w = TILES[t][2] * (SHARE[t] * done + 1) / (used[t] + 1)
            for m in near:
                if m == 1 << t:
                    w *= SAME_BONUS
            weights.append(w)
        pick = rng.choices(options, weights)[0]
        wave[z][x] = 1 << pick
        used[pick] += 1
        done += 1
        if frames is not None and done % FRAME_EVERY == 0:
            frames.append([row[:] for row in wave])
        # 3. propagate
        stack = [(x, z)]
        while stack:
            cx, cz = stack.pop()
            allowed = 0
            for t in tiles_of(wave[cz][cx]):
                allowed |= COMPAT[t]
            for a, b in neighbours(size, cx, cz):
                new = wave[b][a] & allowed
                if new == wave[b][a]:
                    continue
                if new == 0:
                    return None
                wave[b][a] = new
                count = bin(new).count("1")
                if count > 1:
                    buckets[count].append((a, b))
                stack.append((a, b))
    return [[tiles_of(m)[0] for m in row] for row in wave]


def to_heights(tiles, max_step):
    return heights_from_base([[float(TILES[t][1]) for t in row] for row in tiles], max_step)


def heights_from_base(grid, max_step):
    """Blur, spike removal and the step rule, on a grid of base heights."""
    size = len(grid)
    for _ in range(SMOOTH_PASSES):   # same kernel as the constructive blur
        grid = [[(2 * grid[z][x] + grid[z][max(x - 1, 0)] + grid[z][min(x + 1, size - 1)]
                  + grid[max(z - 1, 0)][x] + grid[min(z + 1, size - 1)][x]) / 6
                 for x in range(size)] for z in range(size)]
    grid = [[min(MAX_H, max(0, round(h))) for h in row] for row in grid]
    # Spikes and pits: a cell higher (lower) than all 4 neighbours drops (rises) to the closest one.
    for _ in range(2):
        for z in range(size):
            for x in range(size):
                nb = [grid[b][a] for a, b in neighbours(size, x, z)]
                grid[z][x] = max(min(nb), min(max(nb), grid[z][x]))
    # Step rule: lower every cell to at most max_step above its lowest neighbour, until stable.
    # Heights only go down, so this always ends; it turns steep borders into slopes.
    changed = True
    while changed:
        changed = False
        for z in range(size):
            for x in range(size):
                cap = min(grid[b][a] for a, b in neighbours(size, x, z)) + max_step
                if grid[z][x] > cap:
                    grid[z][x] = cap
                    changed = True
    return grid


def generate(size=64, max_step=2, seed=1337):
    rng = random.Random(seed)
    tiles = None
    while tiles is None:   # restart on contradiction (rare with these rules)
        tiles = collapse(size, rng)
    return to_heights(tiles, max_step)


def expected_base(wave):
    """Base height per cell of a half-collapsed wave: the mean of the tiles still possible."""
    return [[sum(TILES[t][1] for t in tiles_of(m)) / bin(m).count("1") for m in row] for row in wave]


def generate_run(size=64, max_step=2, seed=1337, count=40):
    """Same terrain as generate(), plus `count` frames of the run for the viewer's play button:
    (cells decided, height grid). An undecided cell shows the mean height of its remaining tiles,
    so the map goes from a blurry average to the final terrain."""
    rng = random.Random(seed)
    tiles, frames = None, []
    while tiles is None:
        frames = []
        tiles = collapse(size, rng, frames)
    final = to_heights(tiles, max_step)
    picked = [frames[i * len(frames) // (count - 1)] for i in range(count - 1)] if len(frames) >= count else frames
    run = [(sum(bin(m).count("1") == 1 for row in w for m in row),
            heights_from_base(expected_base(w), max_step)) for w in picked]
    run.append((size * size, final))
    return final, run


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--size", type=int, default=64)
    ap.add_argument("--max-step", type=int, default=2, help="largest height difference between neighbours")
    ap.add_argument("--seed", type=int, default=1337)
    ap.add_argument("--out", default="output/wfc.png")
    args = ap.parse_args()

    grid = generate(args.size, args.max_step, args.seed)
    os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
    write_png(args.out, grid)
    with open(os.path.splitext(args.out)[0] + ".json", "w") as f:
        json.dump(grid, f)
    frac, step, avg, spikes, lo, hi = stats(grid)
    print(f"wrote {args.out}  heights {lo}..{hi}  max step {step}  avg step {avg:.2f}  "
          f"spikes/pits {spikes}  " + "  ".join(f"{k} {v:.0%}" for k, v in frac.items()))


if __name__ == "__main__":
    main()
