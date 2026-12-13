"""Ablation study of our Wave Function Collapse terrain generator.

The best way to learn what a part of an algorithm does is to change or remove it and watch
what happens. This script runs the WFC of wfc.py with one part changed at a time ("one factor
at a time"), over the same seeds, and scores every terrain with the project's fitness
function (search.py) and with a few extra measures. Nothing here is simulated or hand-picked:
every number in docs/WFC_ABLATION_STUDY.md comes from a run of this script.

The generator below is a copy of wfc.py's collapse() with the parts made switchable. With the
default configuration (BASE) it is the same algorithm; `check_baseline()` verifies that the
height pipeline gives the very same terrain as wfc.py on the same tile grid.

    python wfc_study.py                    # 30 seeds, all experiments -> ../data/wfc_study.json
    python wfc_study.py --seeds 5          # quick run
    python wfc_study.py --figures          # also draw the figures into ../docs/img
"""
import argparse
import heapq
import json
import math
import os
import random
import time
from multiprocessing import Pool

import numpy as np

import constructive as c
import search
import wfc

N = wfc.N
ALL = wfc.ALL
SIZE = 64

# The reference configuration: exactly what wfc.py does.
BASE = dict(entropy="count",     # which undecided cell to collapse next
            radius=1,            # adjacency: neighbours may differ by at most this many tile levels
            weights="tuned",     # tile weights: "tuned" (wfc.TILES) or "uniform"
            same_bonus=10.0,     # weight multiplier per decided neighbour holding the same tile
            balance=True,        # push each tile toward its target share of the map
            passes=5,            # blur passes on the heights
            spikes=True,         # remove single-cell spikes and pits
            steprule=True,       # lower cells so no neighbour step exceeds max_step
            max_step=2)

# (group, name, what changes, overrides)
EXPERIMENTS = [
    ("baseline", "baseline", "our WFC, as in wfc.py", {}),

    ("entropy", "Shannon entropy", "classic weighted Shannon entropy instead of the option count", dict(entropy="shannon")),
    ("entropy", "random order", "next cell chosen at random (no entropy at all)", dict(entropy="random")),
    ("entropy", "scanline order", "cells collapsed row by row, left to right", dict(entropy="scanline")),
    ("entropy", "most options first", "inverted: the cell with the MOST options goes first", dict(entropy="most")),

    ("adjacency", "same tile only (r=0)", "a neighbour must hold the same tile", dict(radius=0)),
    ("adjacency", "+-2 levels (r=2)", "neighbours may differ by up to 2 levels", dict(radius=2)),
    ("adjacency", "+-3 levels (r=3)", "neighbours may differ by up to 3 levels", dict(radius=3)),
    ("adjacency", "no rule (r=7)", "any tile next to any tile: no propagation at all", dict(radius=N)),

    ("choice", "uniform weights", "all tiles equally likely (weight 1)", dict(weights="uniform")),
    ("choice", "no same-tile bonus", "SAME_BONUS = 1", dict(same_bonus=1.0)),
    ("choice", "same bonus 3", "SAME_BONUS = 3", dict(same_bonus=3.0)),
    ("choice", "same bonus 5", "SAME_BONUS = 5", dict(same_bonus=5.0)),
    ("choice", "same bonus 20", "SAME_BONUS = 20", dict(same_bonus=20.0)),
    ("choice", "same bonus 30", "SAME_BONUS = 30", dict(same_bonus=30.0)),
    ("choice", "same bonus 100", "SAME_BONUS = 100", dict(same_bonus=100.0)),
    ("choice", "no balance factor", "tile shares are no longer corrected during the run", dict(balance=False)),
    ("choice", "no weights, bonus or balance", "uniform weights, SAME_BONUS 1, no balance: only the adjacency rule is left",
     dict(weights="uniform", same_bonus=1.0, balance=False)),

    ("post", "no blur (0 passes)", "SMOOTH_PASSES = 0", dict(passes=0)),
    ("post", "1 blur pass", "SMOOTH_PASSES = 1", dict(passes=1)),
    ("post", "2 blur passes", "SMOOTH_PASSES = 2", dict(passes=2)),
    ("post", "10 blur passes", "SMOOTH_PASSES = 10", dict(passes=10)),
    ("post", "no spike removal", "single-cell spikes and pits are kept", dict(spikes=False)),
    ("post", "no step rule", "cells are not lowered to respect max_step", dict(steprule=False)),
    ("post", "no post-processing", "tile base heights only: no blur, spikes or step rule",
     dict(passes=0, spikes=False, steprule=False)),
    ("post", "max_step 1", "neighbours differ by at most 1", dict(max_step=1)),
    ("post", "max_step 3", "neighbours differ by at most 3", dict(max_step=3)),
]


# ---------------------------------------------------------------- the switchable generator

def _entropy_table():
    """Weighted Shannon entropy of every set of possible tiles (indexed by bit mask)."""
    w = [t[2] for t in wfc.TILES]
    table = [0.0] * (ALL + 1)
    for m in range(1, ALL + 1):
        ws = [w[t] for t in range(N) if m >> t & 1]
        s = sum(ws)
        table[m] = math.log(s) - sum(x * math.log(x) for x in ws) / s
    return table


ENTROPY = _entropy_table()
POP = [bin(m).count("1") for m in range(ALL + 1)]


def collapse(size, rng, cfg):
    """One WFC run. Returns (tile grid or None on a contradiction)."""
    radius = cfg["radius"]
    compat = [sum(1 << u for u in range(N) if abs(u - t) <= radius) for t in range(N)]
    base_w = [t[2] for t in wfc.TILES] if cfg["weights"] == "tuned" else [1.0] * N
    share = [w / sum(base_w) for w in base_w]
    mode = cfg["entropy"]

    def key(mask, x, z):
        if mode == "count":
            return POP[mask]
        if mode == "shannon":
            return ENTROPY[mask]
        if mode == "most":
            return -POP[mask]
        if mode == "random":
            return rng.random()
        return z * size + x          # scanline

    wave = [[ALL] * size for _ in range(size)]
    heap = [(key(ALL, x, z), rng.random(), x, z, ALL) for z in range(size) for x in range(size)]
    heapq.heapify(heap)
    used, done = [0] * N, 0
    while heap:
        _, _, x, z, mask = heapq.heappop(heap)
        if wave[z][x] != mask or POP[mask] == 1:      # stale entry, or already decided
            continue
        options = [t for t in range(N) if mask >> t & 1]
        near = [wave[b][a] for a, b in wfc.neighbours(size, x, z)]
        weights = []
        for t in options:
            w = base_w[t]
            if cfg["balance"]:
                w *= (share[t] * done + 1) / (used[t] + 1)
            for m in near:
                if m == 1 << t:
                    w *= cfg["same_bonus"]
            weights.append(w)
        pick = rng.choices(options, weights)[0]
        wave[z][x] = 1 << pick
        used[pick] += 1
        done += 1
        stack = [(x, z)]
        while stack:
            cx, cz = stack.pop()
            allowed = 0
            for t in range(N):
                if wave[cz][cx] >> t & 1:
                    allowed |= compat[t]
            for a, b in wfc.neighbours(size, cx, cz):
                new = wave[b][a] & allowed
                if new == wave[b][a]:
                    continue
                if new == 0:
                    return None
                wave[b][a] = new
                if POP[new] > 1:
                    heapq.heappush(heap, (key(new, a, b), rng.random(), a, b, new))
                stack.append((a, b))
    return [[next(t for t in range(N) if m >> t & 1) for m in row] for row in wave]


def heights(tiles, cfg):
    """Tiles -> heights, with every post-processing step switchable (see wfc.heights_from_base)."""
    size = len(tiles)
    grid = [[float(wfc.TILES[t][1]) for t in row] for row in tiles]
    for _ in range(cfg["passes"]):
        grid = [[(2 * grid[z][x] + grid[z][max(x - 1, 0)] + grid[z][min(x + 1, size - 1)]
                  + grid[max(z - 1, 0)][x] + grid[min(z + 1, size - 1)][x]) / 6
                 for x in range(size)] for z in range(size)]
    grid = [[min(c.MAX_H, max(0, round(h))) for h in row] for row in grid]
    if cfg["spikes"]:
        for _ in range(2):
            for z in range(size):
                for x in range(size):
                    nb = [grid[b][a] for a, b in wfc.neighbours(size, x, z)]
                    grid[z][x] = max(min(nb), min(max(nb), grid[z][x]))
    if cfg["steprule"]:
        changed = True
        while changed:
            changed = False
            for z in range(size):
                for x in range(size):
                    cap = min(grid[b][a] for a, b in wfc.neighbours(size, x, z)) + cfg["max_step"]
                    if grid[z][x] > cap:
                        grid[z][x] = cap
                        changed = True
    return grid


def check_baseline():
    """The switchable pipeline must equal wfc.py's on the reference configuration."""
    rng = random.Random(0)
    for seed in range(5):
        tiles = None
        while tiles is None:
            tiles = wfc.collapse(SIZE, random.Random(seed))
        assert heights(tiles, BASE) == wfc.to_heights(tiles, BASE["max_step"]), "height pipeline differs"
    del rng


# ---------------------------------------------------------------- measures

def patches(tiles):
    """Mean size of the connected regions of one tile (large = coherent landscape)."""
    size = len(tiles)
    seen, regions = set(), 0
    for z in range(size):
        for x in range(size):
            if (x, z) in seen:
                continue
            regions += 1
            seen.add((x, z))
            stack = [(x, z)]
            while stack:
                cx, cz = stack.pop()
                for a, b in wfc.neighbours(size, cx, cz):
                    if (a, b) not in seen and tiles[b][a] == tiles[z][x]:
                        seen.add((a, b))
                        stack.append((a, b))
    return size * size / regions


def measure(grid):
    g = np.array(grid)
    terms = search.fitness_terms(g)
    fit = sum(search.WEIGHTS[k] * v for k, v in terms.items())
    frac, _, avg_step, spikes, _, _ = c.stats(grid)
    cl = search.classes(g)
    share = np.bincount(cl.ravel(), minlength=3) / cl.size
    dz, dx = np.abs(np.diff(g, axis=0)), np.abs(np.diff(g, axis=1))
    return dict(fitness=fit, **terms, avg_step=avg_step, spikes=spikes,
                water=share[0], land=share[1], mountain=share[2],
                relief=float(g.std()),                                     # height spread: flat map = 0
                max_jump=int(max(dz.max(), dx.max())),                     # largest neighbour height difference
                cliffs=float(((dz > search.MAX_STEP).mean() + (dx > search.MAX_STEP).mean()) / 2))


def run_one(job):
    name, cfg, seed = job
    rng = random.Random(seed)
    tiles, restarts, t0 = None, -1, time.time()
    while tiles is None:
        restarts += 1
        tiles = collapse(SIZE, rng, cfg)
    final = heights(tiles, cfg)
    elapsed = time.time() - t0
    raw = heights(tiles, dict(cfg, passes=0, spikes=False, steprule=False))
    out = measure(final)
    out["raw_fitness"] = measure(raw)["fitness"]
    out["raw_avg_step"] = measure(raw)["avg_step"]
    counts = np.bincount([t for row in tiles for t in row], minlength=N) / (SIZE * SIZE)
    target = np.array([t[2] for t in wfc.TILES], dtype=float)
    target /= target.sum()
    out["tile_share_error"] = float(np.abs(counts - target).sum() / 2)   # 0 = the wanted tile mix
    out["tiles_used"] = int((counts > 0).sum())
    out["patch_size"] = patches(tiles)
    out["restarts"] = restarts
    out["seconds"] = elapsed
    return name, seed, out, final


# ---------------------------------------------------------------- reporting

def summarise(rows, base_rows):
    keys = [k for k in rows[0] if isinstance(rows[0][k], (int, float))]
    s = {k: [float(r[k]) for r in rows] for k in keys}
    out = {k: {"mean": float(np.mean(v)), "std": float(np.std(v))} for k, v in s.items()}
    out["delta_fitness"] = float(np.mean(np.array(s["fitness"]) - np.array([r["fitness"] for r in base_rows])))
    out["better_than_base"] = int(sum(a > b + 1e-12 for a, b in zip(s["fitness"], (r["fitness"] for r in base_rows))))
    out["worse_than_base"] = int(sum(a < b - 1e-12 for a, b in zip(s["fitness"], (r["fitness"] for r in base_rows))))
    return out


def figures(results, samples, outdir):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    os.makedirs(outdir, exist_ok=True)
    seed = min(samples[EXPERIMENTS[0][1]])

    def panel(names, path, title, cols):
        rows = math.ceil(len(names) / cols)
        fig, axes = plt.subplots(rows, cols, figsize=(3.2 * cols, 3.4 * rows))
        for ax in np.ravel(axes):
            ax.axis("off")
        for ax, n in zip(np.ravel(axes), names):
            g = np.array(samples[n][seed])
            ax.imshow(g, cmap="terrain", vmin=0, vmax=c.MAX_H)
            m = results[n]["fitness"]["mean"]
            ax.set_title(f"{n}\nthis map {search.fitness(g):.2f}   mean {m:.2f}", fontsize=8)
        fig.suptitle(title + f"  (seed {seed})", fontsize=10)
        fig.tight_layout()
        fig.savefig(path, dpi=110)
        plt.close(fig)

    by = {}
    for grp, name, _, _ in EXPERIMENTS:
        by.setdefault(grp, []).append(name)
    base = "baseline"
    panel([base] + by["entropy"], os.path.join(outdir, "study_entropy.png"), "Entropy function", 3)
    panel([base] + by["adjacency"], os.path.join(outdir, "study_adjacency.png"), "Adjacency rule", 3)
    panel([base] + by["choice"], os.path.join(outdir, "study_choice.png"), "Tile choice (weights, bonus, balance)", 4)
    panel([base] + by["post"], os.path.join(outdir, "study_post.png"), "Post-processing", 4)

    names = [e[1] for e in EXPERIMENTS]
    fig, ax = plt.subplots(figsize=(9, 0.32 * len(names) + 1))
    means = [results[n]["fitness"]["mean"] for n in names]
    stds = [results[n]["fitness"]["std"] for n in names]
    colors = {"baseline": "#222222", "entropy": "#c0392b", "adjacency": "#2980b9", "choice": "#27ae60", "post": "#8e44ad"}
    cols = [colors[e[0]] for e in EXPERIMENTS]
    ax.barh(range(len(names)), means, xerr=stds, color=cols, ecolor="#999999")
    ax.set_yticks(range(len(names)))
    ax.set_yticklabels(names, fontsize=8)
    ax.invert_yaxis()
    ax.axvline(means[0], color="#222222", ls="--", lw=0.8)
    ax.set_xlabel("mean fitness over seeds (bar = standard deviation)")
    fig.tight_layout()
    fig.savefig(os.path.join(outdir, "study_fitness.png"), dpi=110)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--seeds", type=int, default=30)
    ap.add_argument("--out", default="../data/wfc_study.json")
    ap.add_argument("--figures", action="store_true")
    ap.add_argument("--figdir", default="../docs/img")
    args = ap.parse_args()

    check_baseline()
    print("baseline pipeline identical to wfc.py: ok")
    seeds = list(range(1, args.seeds + 1))
    jobs = [(name, dict(BASE, **over), s) for _, name, _, over in EXPERIMENTS for s in seeds]
    t0 = time.time()
    with Pool() as pool:
        done = pool.map(run_one, jobs, chunksize=4)
    print(f"{len(jobs)} runs in {time.time() - t0:.0f}s")

    rows, samples = {}, {}
    for name, seed, out, final in done:
        rows.setdefault(name, {})[seed] = out
        if seed <= 3:
            samples.setdefault(name, {})[seed] = final
    base_rows = [rows["baseline"][s] for s in seeds]
    results = {name: summarise([rows[name][s] for s in seeds], base_rows) for name in rows}
    info = {name: dict(group=g, what=w, overrides=over) for g, name, w, over in EXPERIMENTS}
    os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
    with open(args.out, "w") as f:
        json.dump(dict(seeds=seeds, size=SIZE, base=BASE, info=info, results=results,
                       per_seed_fitness={n: [rows[n][s]["fitness"] for s in seeds] for n in rows}), f, indent=1)
    print("wrote", args.out)

    # sanity check: the switchable baseline should score like wfc.generate itself
    ref = [search.fitness(np.array(wfc.generate(SIZE, BASE["max_step"], s))) for s in seeds]
    print(f"wfc.generate() mean fitness {np.mean(ref):.3f}   study baseline {results['baseline']['fitness']['mean']:.3f}")

    print(f"\n{'experiment':32} {'fit':>6} {'raw':>6} {'dfit':>7} {'b/w':>6} {'step':>5} {'spk':>5} "
          f"{'patch':>6} {'tsErr':>6} {'rst':>5} {'sec':>5}")
    for _, name, _, _ in EXPERIMENTS:
        r = results[name]
        print(f"{name:32} {r['fitness']['mean']:6.3f} {r['raw_fitness']['mean']:6.3f} {r['delta_fitness']:+7.3f} "
              f"{r['better_than_base']:>2}/{r['worse_than_base']:<3} {r['avg_step']['mean']:5.2f} {r['spikes']['mean']:5.1f} "
              f"{r['patch_size']['mean']:6.1f} {r['tile_share_error']['mean']:6.2f} {r['restarts']['mean']:5.1f} {r['seconds']['mean']:5.2f}")
    if args.figures:
        figures(results, samples, args.figdir)
        print("figures in", args.figdir)


if __name__ == "__main__":
    main()
