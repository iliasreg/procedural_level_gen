"""Constructive terrain (brief section 2.1): hand-written rules, no search, no noise.

1. Plan a few mountain peaks. They give a "guide" height that falls off with distance.
2. Fill the height grid cell by cell (row by row, left to right) from the cells already
   placed, with rules that keep the ground calm and the mountains climbing to the peaks.
3. Two clean-up passes: remove single-cell spikes and pits, and flatten mountain regions
   that have no planned peak.

    python constructive.py                       # writes output/constructive.png and .json
    python constructive.py --seed 7 --max-step 1 --peaks 3
"""
import argparse
import json
import math
import os
import random
import struct
import zlib

MAX_H = 40
SEA = 12        # height <= SEA is water
MOUNTAIN = 28   # height >= MOUNTAIN is mountain
MID = 18        # heights are pulled back toward this value
COLORS = {"water": (52, 107, 217), "land": (92, 158, 64), "mountain": (240, 242, 255)}

# Ground rules (problem: messy, jagged ground)
FLAT_P = 0.8          # chance that the random drift is 0 instead of -1/+1
COPY_P = 0.6          # chance a cell copies its left or top neighbour (flat patches)
LAND_STEP = 1         # largest neighbour step on low ground; mountains use max_step
HIGH = MOUNTAIN - 6   # from this neighbour height on, the larger step is allowed
SMOOTH_PASSES = 2     # light blur passes after the scan (0 turns smoothing off)
# Mountain rules (problem: no slope up to a peak)
PEAK_MIN = 34         # planned peak height range
PEAK_SLOPE = 1.5      # guide height falls by this many blocks per cell of distance
GUIDE_FLOOR = HIGH    # the guide only acts above this height, so peaks stay local
GUIDE_K = 0.5         # how strongly a cell is pulled up toward the guide height
PEAK_RADIUS = 4       # a mountain region must come within this many cells of a peak


def kind(h):
    return "water" if h <= SEA else "mountain" if h >= MOUNTAIN else "land"


def place_peaks(rng, size, count):
    """Planned peaks (x, z, height), kept apart from each other and away from the edge."""
    peaks, tries = [], 0
    margin, min_dist = size // 8, size / 3
    while len(peaks) < count and tries < 200:
        tries += 1
        x, z = rng.randint(margin, size - 1 - margin), rng.randint(margin, size - 1 - margin)
        if all(math.hypot(x - px, z - pz) >= min_dist for px, pz, _ in peaks):
            peaks.append((x, z, rng.randint(PEAK_MIN, MAX_H)))
    return peaks


def guide_height(peaks, x, z):
    """Height of the cone around the nearest planned peak (0 outside its foothills)."""
    h = max([ph - PEAK_SLOPE * math.hypot(x - px, z - pz) for px, pz, ph in peaks] + [0])
    return h if h >= GUIDE_FLOOR else 0


def neighbours(grid, x, z):
    size = len(grid)
    return [grid[b][a] for a, b in ((x - 1, z), (x + 1, z), (x, z - 1), (x, z + 1))
            if 0 <= a < size and 0 <= b < size]


def blur(grid):
    """Light smoothing: each cell becomes the rounded weighted mean of itself (weight 2) and its
    4 neighbours (weight 1). Out-of-grid neighbours repeat the edge cell, so every cell uses the
    same kernel and the step rule is kept: a mean of values that pairwise differ by at most
    max_step cannot differ by more between adjacent cells, and rounding adds nothing."""
    size = len(grid)
    for _ in range(SMOOTH_PASSES):
        nxt = [row[:] for row in grid]
        for z in range(size):
            for x in range(size):
                h = grid[z][x]
                total = (2 * h + grid[z][max(x - 1, 0)] + grid[z][min(x + 1, size - 1)]
                         + grid[max(z - 1, 0)][x] + grid[min(z + 1, size - 1)][x])
                nxt[z][x] = round(total / 6)
        grid[:] = nxt


def remove_spikes(grid, peaks):
    """A cell higher (or lower) than all its neighbours is set to the highest (lowest)
    neighbour. This keeps the step rule: such a cell is at most max_step above each neighbour,
    so after the change it differs from them by at most max_step - 1. Peaks are left alone."""
    size = len(grid)
    for _ in range(2):
        for z in range(size):
            for x in range(size):
                if any(math.hypot(x - px, z - pz) <= PEAK_RADIUS - 1 for px, pz, _ in peaks):
                    continue
                nb = neighbours(grid, x, z)
                if grid[z][x] > max(nb):
                    grid[z][x] = max(nb)
                elif grid[z][x] < min(nb):
                    grid[z][x] = min(nb)


def flatten_orphan_mountains(grid, peaks):
    """Every mountain region (cells >= MOUNTAIN) must contain a planned peak; others are
    lowered to MOUNTAIN - 1. Their neighbours are <= MOUNTAIN - 1 and within max_step, so
    the step rule still holds."""
    size = len(grid)
    seen = set()
    for z in range(size):
        for x in range(size):
            if grid[z][x] < MOUNTAIN or (x, z) in seen:
                continue
            region, stack = [], [(x, z)]
            seen.add((x, z))
            while stack:
                cx, cz = stack.pop()
                region.append((cx, cz))
                for a, b in ((cx - 1, cz), (cx + 1, cz), (cx, cz - 1), (cx, cz + 1)):
                    if 0 <= a < size and 0 <= b < size and grid[b][a] >= MOUNTAIN and (a, b) not in seen:
                        seen.add((a, b))
                        stack.append((a, b))
            if not any(math.hypot(cx - px, cz - pz) <= PEAK_RADIUS for cx, cz in region for px, pz, _ in peaks):
                for cx, cz in region:
                    grid[cz][cx] = MOUNTAIN - 1


def generate_with_peaks(size=64, max_step=2, seed=1337, peak_count=2):
    rng = random.Random(seed)
    peaks = place_peaks(rng, size, peak_count)
    grid = [[0] * size for _ in range(size)]
    for z in range(size):
        for x in range(size):
            near = [grid[z][x - 1]] if x else []
            if z:
                near.append(grid[z - 1][x])
            if not near:
                grid[z][x] = rng.randint(SEA - 4, MOUNTAIN)   # start cell
                continue
            mean = sum(near) / len(near)
            base = mean
            if x and z:   # continue the local slope: plane through left, top and diagonal cells
                base = (mean + grid[z][x - 1] + grid[z - 1][x] - grid[z - 1][x - 1]) / 2
            pull = max(0.0, guide_height(peaks, x, z) - base) * GUIDE_K   # climb toward a peak
            base += pull
            if pull < 1 and rng.random() < COPY_P:
                target = rng.choice(near)                                   # flat patch
            else:
                target = round(base) + (0 if rng.random() < FLAT_P else rng.choice((-1, 1)))
            if pull == 0 and rng.random() < 0.08:
                target += (MID > mean) - (MID < mean)                       # pull toward MID
            step = max_step if (max(near) >= HIGH or pull >= 1) else min(LAND_STEP, max_step)
            lo, hi = max(0, max(near) - step), min(MAX_H, min(near) + step)
            if lo > hi:
                # Only possible with the small land step. With max_step a legal value always
                # exists: left and top are both within max_step of the diagonal cell, so they
                # differ by at most 2 * max_step.
                lo, hi = max(0, max(near) - max_step), min(MAX_H, min(near) + max_step)
            grid[z][x] = max(lo, min(hi, target))
    blur(grid)
    remove_spikes(grid, peaks)
    flatten_orphan_mountains(grid, peaks)
    return grid, peaks


def generate(size=64, max_step=2, seed=1337, peak_count=2):
    return generate_with_peaks(size, max_step, seed, peak_count)[0]


def stats(grid):
    """(class shares, largest step, average step, spike+pit cells, lowest, highest)."""
    size = len(grid)
    cells = [h for row in grid for h in row]
    frac = {k: sum(kind(h) == k for h in cells) / len(cells) for k in COLORS}
    steps = [abs(a - b) for row in grid for a, b in zip(row, row[1:])]
    steps += [abs(a - b) for r0, r1 in zip(grid, grid[1:]) for a, b in zip(r0, r1)]
    spikes = sum(1 for z in range(size) for x in range(size)
                 if grid[z][x] > max(neighbours(grid, x, z)) or grid[z][x] < min(neighbours(grid, x, z)))
    return frac, max(steps), sum(steps) / len(steps), spikes, min(cells), max(cells)


def write_png(path, grid, scale=8):
    """RGB PNG: terrain class colour, shaded by height. Each cell is scale x scale pixels."""
    size = len(grid)
    rows = []
    for row in grid:
        line = bytearray()
        for h in row:
            shade = 0.75 + 0.25 * h / MAX_H
            line += bytes(min(255, int(c * shade)) for c in COLORS[kind(h)]) * scale
        rows += [b"\x00" + bytes(line)] * scale

    def chunk(tag, data):
        body = tag + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body))
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n")
        f.write(chunk(b"IHDR", struct.pack(">IIBBBBB", size * scale, size * scale, 8, 2, 0, 0, 0)))
        f.write(chunk(b"IDAT", zlib.compress(b"".join(rows), 9)))
        f.write(chunk(b"IEND", b""))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--size", type=int, default=64)
    ap.add_argument("--max-step", type=int, default=2, help="largest height difference between neighbours")
    ap.add_argument("--seed", type=int, default=1337)
    ap.add_argument("--peaks", type=int, default=2, help="number of planned mountain peaks")
    ap.add_argument("--out", default="output/constructive.png")
    args = ap.parse_args()

    grid = generate(args.size, args.max_step, args.seed, args.peaks)
    os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
    write_png(args.out, grid)
    with open(os.path.splitext(args.out)[0] + ".json", "w") as f:
        json.dump(grid, f)
    frac, step, avg, spikes, lo, hi = stats(grid)
    print(f"wrote {args.out}  heights {lo}..{hi}  max step {step}  avg step {avg:.2f}  "
          f"spikes/pits {spikes}  " + "  ".join(f"{k} {v:.0%}" for k, v in frac.items()))


if __name__ == "__main__":
    main()
