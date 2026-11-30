"""Constructive terrain baseline (brief section 2.1): hand-written rules, no search, no noise.

The height grid is filled cell by cell (row by row, left to right). Each cell is placed
under the rules below, using only the cells already placed.

    python constructive.py                       # writes output/constructive.png and .json
    python constructive.py --seed 7 --max-step 1
"""
import argparse
import json
import os
import random
import struct
import zlib

MAX_H = 40
SEA = 12        # height <= SEA is water
MOUNTAIN = 28   # height >= MOUNTAIN is mountain
MID = 18        # heights are pulled back toward this value
COLORS = {"water": (52, 107, 217), "land": (92, 158, 64), "mountain": (240, 242, 255)}


def kind(h):
    return "water" if h <= SEA else "mountain" if h >= MOUNTAIN else "land"


def generate(size=64, max_step=2, seed=1337):
    """Rules: (1) heights stay in 0..MAX_H; (2) a cell differs from its left and top
    neighbours by at most max_step; (3) within that, the cell follows its neighbours' mean
    with a random drift of -1, 0 or +1, so the terrain rolls instead of jumping;
    (4) a pull toward MID keeps the walk from drifting to all sea or all mountain."""
    rng = random.Random(seed)
    grid = [[0] * size for _ in range(size)]
    for z in range(size):
        for x in range(size):
            near = [grid[z][x - 1]] if x else []
            if z:
                near.append(grid[z - 1][x])
            if not near:
                grid[z][x] = rng.randint(SEA - 4, MOUNTAIN)   # start cell
                continue
            lo = max(0, max(near) - max_step)
            hi = min(MAX_H, min(near) + max_step)
            # Left and top differ by at most 2 * max_step (both are within max_step of
            # the diagonal cell), so lo <= hi holds and a legal value always exists.
            mean = sum(near) / len(near)
            target = round(mean) + rng.randint(-1, 1)
            if rng.random() < 0.08:
                target += (MID > mean) - (MID < mean)
            grid[z][x] = max(lo, min(hi, target))
    return grid


def stats(grid):
    cells = [h for row in grid for h in row]
    frac = {k: sum(kind(h) == k for h in cells) / len(cells) for k in COLORS}
    steps = [abs(a - b) for row in grid for a, b in zip(row, row[1:])]
    steps += [abs(a - b) for r0, r1 in zip(grid, grid[1:]) for a, b in zip(r0, r1)]
    return frac, max(steps), min(cells), max(cells)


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
    ap.add_argument("--out", default="output/constructive.png")
    args = ap.parse_args()

    grid = generate(args.size, args.max_step, args.seed)
    os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
    write_png(args.out, grid)
    with open(os.path.splitext(args.out)[0] + ".json", "w") as f:
        json.dump(grid, f)
    frac, step, lo, hi = stats(grid)
    print(f"wrote {args.out}  heights {lo}..{hi}  max neighbour step {step}  "
          + "  ".join(f"{k} {v:.0%}" for k, v in frac.items()))


if __name__ == "__main__":
    main()
