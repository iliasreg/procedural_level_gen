"""Search-based terrain generation (brief section 2.3): hill climbing and a genetic algorithm.

A whole terrain (a height grid) is one point in a huge search space. The fitness function
scores any terrain from 0 (bad) to 1 (good); both algorithms look for a high score. They get the
same number of fitness evaluations, start from random noise, and are compared with the
constructive baseline. The results (30 snapshots per run) go to data/search_results.json,
which the Godot viewer replays.

    python search.py                          # about 2 minutes
    python search.py --evals 50000 --seed 7
"""
import argparse
import json
import os
import random

import numpy as np

import constructive as c

SIZE = 64
MAX_STEP = 2                                           # neighbours should differ by at most this
TARGET = np.array([0.30, 0.55, 0.15])                  # wanted share of water, land, mountain
WEIGHTS = {"proportions": 0.3, "smooth": 0.4, "isolated": 0.15, "spawn": 0.15}


def classes(grid):
    """0 = water, 1 = land, 2 = mountain, per cell."""
    return np.where(grid <= c.SEA, 0, np.where(grid >= c.MOUNTAIN, 2, 1))


def fitness_terms(grid):
    """Each term is a score in [0, 1]. They are soft: a worse terrain always scores lower,
    so there is always a direction to improve (a hard 'score 0 if rule broken' would make
    every neighbour equal and leave the search blind)."""
    cl = classes(grid)

    # 1. Proportions: how close are the water/land/mountain shares to the target?
    share = np.bincount(cl.ravel(), minlength=3) / cl.size
    proportions = 1 - np.abs(share - TARGET).sum() / 2

    # 2. Smoothness: the average height jump between neighbouring cells. Every smaller jump scores
    #    higher, so tall spikes are never free.
    mean_step = (np.abs(np.diff(grid, axis=0)).mean() + np.abs(np.diff(grid, axis=1)).mean()) / 2
    smooth = 1 / (1 + mean_step)        # 1 when flat, never exactly 0, so there is always a gradient

    # 3. Isolated cells: a cell whose class matches none of its 4 neighbours (a lone puddle).
    mid = cl[1:-1, 1:-1]
    has_twin = (mid == cl[:-2, 1:-1]) | (mid == cl[2:, 1:-1]) | (mid == cl[1:-1, :-2]) | (mid == cl[1:-1, 2:])
    isolated = max(0.0, 1 - 10 * (1 - has_twin.mean()))      # 10% isolated cells -> 0

    # 4. Spawn: the 8x8 block at the map centre should be flat land.
    h = grid.shape[0] // 2
    block, block_cl = grid[h - 4:h + 4, h - 4:h + 4], cl[h - 4:h + 4, h - 4:h + 4]
    # Average, not product: a product is 0 until both hold, which gives the search no direction.
    spawn = ((block_cl == 1).mean() + max(0.0, 1 - (block.max() - block.min()) / 8)) / 2

    return {"proportions": proportions, "smooth": smooth, "isolated": isolated, "spawn": spawn}


def fitness(grid):
    terms = fitness_terms(grid)
    return sum(WEIGHTS[k] * v for k, v in terms.items())


SNAPSHOTS = 30   # grids saved along each run, so Godot can replay the search


def snapshot(grid, evals):
    terms = fitness_terms(grid)
    return {"evals": evals, "fitness": sum(WEIGHTS[k] * v for k, v in terms.items()),
            "terms": terms, "grid": grid.tolist()}


def nudge(grid, rng, cells):
    """Change `cells` random cells by -2, -1, +1 or +2 (clamped to the height range)."""
    n = grid.shape[0]
    for _ in range(cells):
        x, z = rng.randrange(n), rng.randrange(n)
        grid[z, x] = min(c.MAX_H, max(0, grid[z, x] + rng.choice((-2, -1, 1, 2))))


def hill_climb(grid, evals, rng):
    """Hill climbing: nudge one cell, keep it unless the score drops. One evaluation per step."""
    best = fitness(grid)
    snaps = [snapshot(grid, 0)]
    for i in range(1, evals + 1):
        x, z = rng.randrange(grid.shape[0]), rng.randrange(grid.shape[0])
        old = grid[z, x]
        grid[z, x] = min(c.MAX_H, max(0, old + rng.choice((-2, -1, 1, 2))))
        score = fitness(grid)
        if score >= best:        # not worse: keep (plateaus are fine)
            best = score
        else:
            grid[z, x] = old     # worse: undo
        if i % (evals // SNAPSHOTS) == 0:
            snaps.append(snapshot(grid, i))
    return snaps


def crossover(a, b, rng):
    """Child = copy of parent a with a random rectangle (a quarter to half of each side)
    taken from parent b."""
    n = a.shape[0]
    w, h = rng.randint(n // 4, n // 2), rng.randint(n // 4, n // 2)
    x0, z0 = rng.randrange(n - w + 1), rng.randrange(n - h + 1)
    child = a.copy()
    child[z0:z0 + h, x0:x0 + w] = b[z0:z0 + h, x0:x0 + w]
    return child


def tournament(pop, scores, rng, k=3):
    """Selection: draw k random individuals, the best of them becomes a parent. Better grids
    are chosen more often, but a weak grid can still win a draw of weak competitors."""
    return pop[max(rng.sample(range(len(pop)), k), key=lambda i: scores[i])]


def genetic(pop, evals, rng, mutation_cells=3):
    """Genetic algorithm. Each generation: pick parents by tournament, cross them over,
    mutate the children, then keep the best individuals of parents + children."""
    size = len(pop)
    scores = [fitness(g) for g in pop]
    used = size
    snaps = [snapshot(pop[scores.index(max(scores))], used)]
    next_snap = evals // SNAPSHOTS
    while used + size <= evals:
        children = []
        for _ in range(size):
            child = crossover(tournament(pop, scores, rng), tournament(pop, scores, rng), rng)
            nudge(child, rng, mutation_cells)
            children.append(child)
        child_scores = [fitness(g) for g in children]
        used += size
        ranked = sorted(zip(scores + child_scores, range(2 * size), pop + children), key=lambda r: -r[0])[:size]
        scores = [r[0] for r in ranked]
        pop = [r[2] for r in ranked]
        if used >= next_snap:
            snaps.append(snapshot(pop[0], used))
            next_snap += evals // SNAPSHOTS
    return snaps


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--evals", type=int, default=200_000, help="fitness evaluations each algorithm may use")
    ap.add_argument("--seed", type=int, default=1337)
    ap.add_argument("--population", type=int, default=30)
    ap.add_argument("--out", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "search_results.json"))
    args = ap.parse_args()

    nprng = np.random.default_rng(args.seed)
    random_grid = lambda: nprng.integers(0, c.MAX_H + 1, size=(SIZE, SIZE))
    results = {
        "constructive": [snapshot(np.array(c.generate(SIZE, MAX_STEP, args.seed)), 0)],
        "hill_climbing": hill_climb(random_grid(), args.evals, random.Random(args.seed)),
        "genetic": genetic([random_grid() for _ in range(args.population)], args.evals, random.Random(args.seed)),
    }
    print(f"{'algorithm':<15}{'start':>8}{'final':>8}   final terms")
    for name, snaps in results.items():
        last = snaps[-1]
        print(f"{name:<15}{snaps[0]['fitness']:>8.3f}{last['fitness']:>8.3f}   "
              + "  ".join(f"{k} {v:.2f}" for k, v in last["terms"].items()))
    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    with open(args.out, "w") as f:
        json.dump({"size": SIZE, "evals": args.evals, "seed": args.seed, "results": results}, f, separators=(",", ":"))


if __name__ == "__main__":
    main()
