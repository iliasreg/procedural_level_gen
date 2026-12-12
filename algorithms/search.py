"""Search-based terrain generation (brief section 2.3): hill climbing and a genetic algorithm.

A whole terrain (a height grid) is one point in a huge search space. The fitness function
scores any terrain from 0 (bad) to 1 (good); both algorithms look for a high score.

Fair comparison: for each seed, both algorithms start from the same 30 random-noise grids
(hill climbing from the best one, the genetic algorithm from the best 10; both pay the same 30
evaluations to choose), get the same budget of fitness evaluations, and use the same set of
local changes ("moves"). A third run, the genetic algorithm without crossover, shows whether
crossover actually helps. The
constructive baseline is scored with the same function. Everything is repeated over several
seeds, so the report can give a mean and a spread instead of one lucky run.

    python search.py                              # 10 seeds, 200 000 evaluations each
    python search.py --seeds 101 102 --evals 50000 --out /tmp/test.json
"""
import argparse
import json
import math
import os
import random
import time
from multiprocessing import get_context

import numpy as np

import constructive as c
import wfc

SIZE = 64
MAX_STEP = 2                                           # neighbours should differ by at most this
TARGET = np.array([0.30, 0.55, 0.15])                  # wanted share of water, land, mountain
WEIGHTS = {"proportions": 0.3, "smooth": 0.4, "isolated": 0.15, "spawn": 0.15}
POOL = 30                                              # random grids both algorithms choose their start from
POP = 10                                               # genetic algorithm population
MUTATIONS = (4, 10)                                    # moves applied to each child
CURVE_POINTS = 100                                     # fitness-curve samples per run
SNAPSHOTS = 40                                         # grids saved per run, for the viewer
MOVE_WEIGHTS = (("nudge", 0.2), ("smooth_cell", 0.3), ("smooth_block", 0.25), ("hill", 0.25))


# ---------------------------------------------------------------- fitness

def classes(grid):
    """0 = water, 1 = land, 2 = mountain, per cell."""
    return np.where(grid <= c.SEA, 0, np.where(grid >= c.MOUNTAIN, 2, 1))


def fitness_terms(grid):
    """Each term is a score in [0, 1]. They are soft: a worse terrain always scores lower,
    so there is always a direction to improve (a hard 'score 0 if rule broken' would make
    every neighbour equal and leave the search blind)."""
    cl = classes(grid)

    # 1. Mix: how close are the water/land/mountain shares to the target?
    share = np.bincount(cl.ravel(), minlength=3) / cl.size
    proportions = 1 - np.abs(share - TARGET).sum() / 2

    # 2. Smoothness: average height jump between neighbouring cells, plus an extra charge for
    #    "cliffs" (jumps above MAX_STEP). Every smaller jump scores higher, so tall spikes are
    #    never free and a map made only of gentle slopes scores close to 1.
    dz, dx = np.abs(np.diff(grid, axis=0)), np.abs(np.diff(grid, axis=1))
    mean_step = (dz.mean() + dx.mean()) / 2
    cliffs = ((dz > MAX_STEP).mean() + (dx > MAX_STEP).mean()) / 2
    smooth = 1 / (1 + mean_step + 10 * cliffs)

    # 3. Isolated cells: a cell whose class matches none of its 4 neighbours (a lone puddle).
    mid = cl[1:-1, 1:-1]
    has_twin = (mid == cl[:-2, 1:-1]) | (mid == cl[2:, 1:-1]) | (mid == cl[1:-1, :-2]) | (mid == cl[1:-1, 2:])
    isolated = max(0.0, 1 - 10 * (1 - has_twin.mean()))      # 10% isolated cells -> 0

    # 4. Spawn: the 8x8 block at the map centre should be flat land.
    h = grid.shape[0] // 2
    block, block_cl = grid[h - 4:h + 4, h - 4:h + 4], cl[h - 4:h + 4, h - 4:h + 4]
    # Average, not product: a product is 0 until both hold, which gives the search no direction.
    spawn = ((block_cl == 1).mean() + max(0.0, 1 - (block.max() - block.min()) / 8)) / 2

    return {"proportions": float(proportions), "smooth": float(smooth),
            "isolated": float(isolated), "spawn": float(spawn)}


def fitness(grid):
    terms = fitness_terms(grid)
    return sum(WEIGHTS[k] * v for k, v in terms.items())


# ---------------------------------------------------------------- moves (the neighbourhood)
# A move changes a grid a little. Hill climbing proposes one move per step; the genetic
# algorithm uses the same moves as mutation. Different sizes let the search both polish
# single cells and reshape whole hills.

def move_nudge(g, rng):
    """One cell goes up or down by 1-2."""
    n = g.shape[0]
    x, z = rng.randrange(n), rng.randrange(n)
    g[z, x] = min(c.MAX_H, max(0, g[z, x] + rng.choice((-2, -1, 1, 2))))


def move_smooth_cell(g, rng):
    """One cell takes the average of its 4 neighbours (removes a spike or a pit)."""
    n = g.shape[0]
    x, z = rng.randrange(n), rng.randrange(n)
    near = [g[zz, xx] for zz, xx in ((z - 1, x), (z + 1, x), (z, x - 1), (z, x + 1)) if 0 <= zz < n and 0 <= xx < n]
    g[z, x] = int(round(sum(near) / len(near)))


def move_smooth_block(g, rng):
    """A square patch (3-8 cells wide) is replaced by its 3x3 box blur."""
    n = g.shape[0]
    k = rng.randint(3, 8)
    x0, z0 = rng.randrange(n - k + 1), rng.randrange(n - k + 1)
    pad = np.pad(g, 1, mode="edge")
    blur = sum(pad[1 + dz:1 + dz + n, 1 + dx:1 + dx + n] for dz in (-1, 0, 1) for dx in (-1, 0, 1)) / 9.0
    g[z0:z0 + k, x0:x0 + k] = np.rint(blur[z0:z0 + k, x0:x0 + k]).astype(g.dtype)


def move_hill(g, rng):
    """Raise a round hill (or dig a basin): a cone of radius 3-10 and peak change 2-8."""
    n = g.shape[0]
    r = rng.randint(3, 10)
    cx, cz = rng.randrange(n), rng.randrange(n)
    peak = rng.choice((-1, 1)) * rng.randint(2, 8)
    z0, z1, x0, x1 = max(0, cz - r), min(n, cz + r + 1), max(0, cx - r), min(n, cx + r + 1)
    zz, xx = np.mgrid[z0:z1, x0:x1]
    cone = np.clip(1 - np.hypot(zz - cz, xx - cx) / r, 0, None)
    g[z0:z1, x0:x1] = np.clip(g[z0:z1, x0:x1] + np.rint(peak * cone).astype(g.dtype), 0, c.MAX_H)


MOVES = {"nudge": move_nudge, "smooth_cell": move_smooth_cell, "smooth_block": move_smooth_block, "hill": move_hill}


def random_move(g, rng):
    name = rng.choices([m for m, _ in MOVE_WEIGHTS], [w for _, w in MOVE_WEIGHTS])[0]
    MOVES[name](g, rng)


# ---------------------------------------------------------------- recording

def snapshot(grid, evals):
    terms = fitness_terms(grid)
    return {"evals": int(evals), "fitness": sum(WEIGHTS[k] * v for k, v in terms.items()),
            "terms": terms, "grid": grid.tolist()}


class Recorder:
    """Collects a fitness curve (cheap, many points) and grid snapshots (few, spaced densely
    at the start where most of the progress happens)."""

    def __init__(self, evals):
        self.evals = evals
        self.curve_at = [round(evals * k / CURVE_POINTS) for k in range(CURVE_POINTS + 1)]
        self.snap_at = [round(evals * (k / SNAPSHOTS) ** 2) for k in range(SNAPSHOTS + 1)]
        self.curve, self.snaps = [], []

    def update(self, used, grid, score):
        while len(self.curve) < len(self.curve_at) and used >= self.curve_at[len(self.curve)]:
            self.curve.append(score)
        while len(self.snaps) < len(self.snap_at) and used >= self.snap_at[len(self.snaps)]:
            self.snaps.append(snapshot(grid, used))

    def finish(self, grid, score):
        self.update(self.evals, grid, score)      # fill the tail with the final state
        self.snaps[-1]["evals"] = self.evals


# ---------------------------------------------------------------- the two algorithms

def hill_climb(start, best, evals, rng, rec):
    """Hill climbing: propose one move, keep it unless the score drops. One evaluation per step."""
    g = start.copy()
    used = POOL                                   # choosing the start already cost POOL evaluations
    rec.update(0, g, best)
    while used < evals:
        cand = g.copy()
        random_move(cand, rng)
        score = fitness(cand)
        used += 1
        if score >= best:                         # not worse: keep (plateaus are fine)
            g, best = cand, score
        rec.update(used, g, best)
    rec.finish(g, best)


def crossover(a, b, rng):
    """Child = parent a with a random rectangle (a quarter to half of each side) taken from
    parent b, either copied or averaged with a (averaging blends the seam)."""
    n = a.shape[0]
    w, h = rng.randint(n // 4, n // 2), rng.randint(n // 4, n // 2)
    x0, z0 = rng.randrange(n - w + 1), rng.randrange(n - h + 1)
    child = a.copy()
    if rng.random() < 0.5:
        child[z0:z0 + h, x0:x0 + w] = b[z0:z0 + h, x0:x0 + w]
    else:
        child[z0:z0 + h, x0:x0 + w] = np.rint((a[z0:z0 + h, x0:x0 + w] + b[z0:z0 + h, x0:x0 + w]) / 2).astype(a.dtype)
    return child


def tournament(scores, rng, k=3):
    """Selection: draw k random individuals, the best of them becomes a parent. Better grids
    are chosen more often, but a weak grid can still win a draw of weak competitors."""
    return max(rng.sample(range(len(scores)), k), key=lambda i: scores[i])


def genetic(pop, scores, evals, rng, rec, mutations=MUTATIONS, cross_p=1.0):
    """Genetic algorithm. Each generation: pick parents by tournament, cross them over (with
    probability cross_p, else clone a parent), mutate the children with a few moves, then keep
    the best individuals of parents + children."""
    used = POOL                                   # choosing the population already cost POOL evaluations
    rec.update(0, pop[0], scores[0])
    while used + len(pop) <= evals:
        children = []
        for _ in range(len(pop)):
            pa, pb = pop[tournament(scores, rng)], pop[tournament(scores, rng)]
            child = crossover(pa, pb, rng) if rng.random() < cross_p else pa.copy()
            for _ in range(rng.randint(*mutations)):
                random_move(child, rng)
            children.append(child)
        child_scores = [fitness(g) for g in children]
        used += len(pop)
        ranked = sorted(zip(scores + child_scores, range(2 * len(pop)), pop + children), key=lambda r: -r[0])[:len(pop)]
        scores, pop = [r[0] for r in ranked], [r[2] for r in ranked]
        rec.update(used, pop[0], scores[0])
    rec.finish(pop[0], scores[0])


# ---------------------------------------------------------------- experiment

def start_population(seed):
    """The same POOL random-noise grids for every algorithm run with this seed, best first."""
    gen = np.random.default_rng(seed)
    pool = [gen.integers(0, c.MAX_H + 1, size=(SIZE, SIZE)) for _ in range(POOL)]
    scored = sorted(((fitness(g), i) for i, g in enumerate(pool)), reverse=True)
    return [pool[i] for _, i in scored], [s for s, _ in scored]


def run_one(job):
    algo, seed, evals = job
    t0 = time.time()
    pool, scores = start_population(seed)
    rng = random.Random(seed * 7919 + len(algo))
    rec = Recorder(evals)
    if algo == "hill_climbing":
        hill_climb(pool[0], scores[0], evals, rng, rec)
    elif algo == "genetic":
        genetic(pool[:POP], scores[:POP], evals, rng, rec)
    else:                                         # genetic_no_crossover: clones + mutation only
        genetic(pool[:POP], scores[:POP], evals, rng, rec, cross_p=0.0)
    return algo, seed, {"curve": rec.curve, "snaps": rec.snaps, "seconds": time.time() - t0}


def mean_std(values):
    a = np.array(values, dtype=float)
    return float(a.mean()), float(a.std(ddof=1)) if len(a) > 1 else 0.0


def summarise(finals_terms):
    """finals_terms: list of (fitness, terms) per seed -> mean/std of fitness and each term."""
    fit = [f for f, _ in finals_terms]
    out = {"final": fit}
    out["mean"], out["std"] = mean_std(fit)
    out["terms_mean"] = {k: mean_std([t[k] for _, t in finals_terms])[0] for k in WEIGHTS}
    out["terms_std"] = {k: mean_std([t[k] for _, t in finals_terms])[1] for k in WEIGHTS}
    return out


def add_wfc(data):
    """Scores the Wave Function Collapse generator (wfc.py) like the constructive baseline: one
    grid per seed, no search. Its "evals" are cells decided, not fitness evaluations. Adds it to a results dict (as made by main) under the key "wfc"."""
    seeds = data["seeds"]
    grids = {s: np.array(wfc.generate(SIZE, MAX_STEP, s)) for s in seeds}
    snaps = {s: snapshot(g, SIZE * SIZE) for s, g in grids.items()}
    data["summary"]["wfc"] = summarise([(snaps[s]["fitness"], snaps[s]["terms"]) for s in seeds])
    base = data["summary"]["constructive"]["final"]
    data["summary"]["wfc"]["beats_baseline"] = int(sum(f > b for f, b in zip(data["summary"]["wfc"]["final"], base)))
    data["curves"]["wfc"] = {"mean": data["summary"]["wfc"]["mean"], "std": data["summary"]["wfc"]["std"]}
    # the showcase seed is replayed: frames of the collapse, ending on the final terrain
    final, run = wfc.generate_run(SIZE, MAX_STEP, data["showcase_seed"])
    assert (np.array(final) == grids[data["showcase_seed"]]).all()
    data["results"]["wfc"] = [snapshot(np.array(g), decided) for decided, g in run]
    sm = data["summary"]["wfc"]
    print(f"{'wfc':<22}{sm['mean']:>8.3f}{sm['std']:>8.3f}{min(sm['final']):>8.3f}{max(sm['final']):>8.3f}"
          f"   {sm['beats_baseline']}/{len(seeds)} beat the constructive baseline   "
          + "  ".join(f"{k} {v:.2f}" for k, v in sm["terms_mean"].items()))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--evals", type=int, default=200_000, help="fitness evaluations each run may use")
    ap.add_argument("--seeds", type=int, nargs="+", default=list(range(1, 11)))
    ap.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) - 2))
    ap.add_argument("--out", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "search_results.json"))
    ap.add_argument("--add-wfc", action="store_true",
                    help="only add the WFC generator to the existing --out file (no search is run)")
    args = ap.parse_args()

    if args.add_wfc:
        with open(args.out) as f:
            data = json.load(f)
        add_wfc(data)
        with open(args.out, "w") as f:
            json.dump(data, f, separators=(",", ":"))
        return

    algos = ("hill_climbing", "genetic", "genetic_no_crossover")
    jobs = [(a, s, args.evals) for s in args.seeds for a in algos]
    runs = {a: {} for a in algos}
    with get_context("fork").Pool(args.workers) as pool:
        for algo, seed, res in pool.imap_unordered(run_one, jobs):
            runs[algo][seed] = res
            print(f"  {algo:<14} seed {seed:<4} final {res['snaps'][-1]['fitness']:.3f}  ({res['seconds']:.0f}s)", flush=True)

    base = {}
    for s in args.seeds:
        grid = np.array(c.generate(SIZE, MAX_STEP, s))
        base[s] = snapshot(grid, 0)

    summary = {"constructive": summarise([(base[s]["fitness"], base[s]["terms"]) for s in args.seeds])}
    curves = {}
    for algo in runs:
        summary[algo] = summarise([(runs[algo][s]["snaps"][-1]["fitness"], runs[algo][s]["snaps"][-1]["terms"]) for s in args.seeds])
        mat = np.array([runs[algo][s]["curve"] for s in args.seeds])
        curves[algo] = {"mean": mat.mean(0).tolist(), "std": (mat.std(0, ddof=1) if len(args.seeds) > 1 else np.zeros(mat.shape[1])).tolist()}
    curves["constructive"] = {"mean": summary["constructive"]["mean"], "std": summary["constructive"]["std"]}
    for algo in runs:
        summary[algo]["beats_baseline"] = int(sum(f > b for f, b in zip(summary[algo]["final"], summary["constructive"]["final"])))

    # The viewer replays one seed: the one whose hill-climbing result is the median.
    ranked = sorted(args.seeds, key=lambda s: runs["hill_climbing"][s]["snaps"][-1]["fitness"])
    showcase = ranked[len(ranked) // 2]
    results = {"constructive": [base[showcase]],
               "hill_climbing": runs["hill_climbing"][showcase]["snaps"],
               "genetic": runs["genetic"][showcase]["snaps"],
               "genetic_no_crossover": runs["genetic_no_crossover"][showcase]["snaps"]}

    print(f"\n{'':<22}{'mean':>8}{'std':>8}{'min':>8}{'max':>8}   beats baseline   mean terms")
    for name in ("constructive", "hill_climbing", "genetic", "genetic_no_crossover"):
        s = summary[name]
        print(f"{name:<22}{s['mean']:>8.3f}{s['std']:>8.3f}{min(s['final']):>8.3f}{max(s['final']):>8.3f}"
              f"   {str(s.get('beats_baseline', '-')) + '/' + str(len(args.seeds)):<14}"
              + "  ".join(f"{k} {v:.2f}" for k, v in s["terms_mean"].items()))
    print(f"showcase seed (median hill climbing): {showcase}")

    data = {"size": SIZE, "evals": args.evals, "seeds": args.seeds, "showcase_seed": showcase,
            "weights": WEIGHTS, "target": TARGET.tolist(), "summary": summary, "curves": curves,
            "results": results}
    add_wfc(data)
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, "w") as f:
        json.dump(data, f, separators=(",", ":"))


if __name__ == "__main__":
    main()
