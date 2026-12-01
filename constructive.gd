extends RefCounted
## Constructive terrain (rule-based, no noise, no search).
## Port of algorithms/constructive.py:
##  1. plan a few mountain peaks (they give a guide height that falls off with distance);
##  2. fill the grid cell by cell, row by row, from the left and top cells already placed,
##     with rules that keep the ground calm and the mountains climbing to the peaks;
##  3. clean up: remove single-cell spikes and pits, flatten mountain regions with no peak.

const MAX_H := 40
const SEA := 12        # height <= SEA is water
const MOUNTAIN := 28   # height >= MOUNTAIN is mountain
const MID := 18        # heights are pulled back toward this value

# Ground rules (calm, flat-ish land)
const FLAT_P := 0.8          # chance that the random drift is 0 instead of -1/+1
const COPY_P := 0.6          # chance a cell copies its left or top neighbour (flat patches)
const SMOOTH_PASSES := 2     # light blur passes after the scan (0 turns smoothing off)
const LAND_STEP := 1         # largest neighbour step on low ground; mountains use max_step
const HIGH := MOUNTAIN - 6   # from this neighbour height on, the larger step is allowed
# Mountain rules (slope up to a peak)
const PEAK_MIN := 34         # planned peak height range is PEAK_MIN..MAX_H
const PEAK_SLOPE := 1.5      # guide height falls by this many blocks per cell of distance
const GUIDE_FLOOR := HIGH    # the guide only acts above this height, so peaks stay local
const GUIDE_K := 0.5         # how strongly a cell is pulled up toward the guide height
const PEAK_RADIUS := 4       # a mountain region must come within this many cells of a peak

var size: int
var rows: Array[PackedInt32Array] = []
var peaks: Array[Vector3i] = []   # planned peaks: x = column, y = row (z), z = height


func _init(grid_size: int, max_step: int, seed_value: int, peak_count: int = 2) -> void:
	size = grid_size
	var rng := RandomNumberGenerator.new()
	rng.seed = seed_value
	_place_peaks(rng, peak_count)
	for z in size:
		var row := PackedInt32Array()
		row.resize(size)
		rows.append(row)
		for x in size:
			var near: Array[int] = []
			if x > 0:
				near.append(row[x - 1])
			if z > 0:
				near.append(rows[z - 1][x])
			if near.is_empty():
				row[x] = rng.randi_range(SEA - 4, MOUNTAIN)   # start cell
				continue
			var mean := float(near.reduce(func(a, b): return a + b)) / near.size()
			var base := mean
			if x > 0 and z > 0:   # continue the local slope: plane through left, top and diagonal
				base = (mean + row[x - 1] + rows[z - 1][x] - rows[z - 1][x - 1]) / 2.0
			var pull := maxf(0.0, _guide(x, z) - base) * GUIDE_K   # climb toward a peak
			base += pull
			var target: int
			if pull < 1.0 and rng.randf() < COPY_P:
				target = near[rng.randi() % near.size()]                              # flat patch
			else:
				target = roundi(base) + (0 if rng.randf() < FLAT_P else rng.randi_range(0, 1) * 2 - 1)
			if pull == 0.0 and rng.randf() < 0.08:
				target += int(signf(MID - mean))                                      # pull toward MID
			var step: int = max_step if (near.max() >= HIGH or pull >= 1.0) else mini(LAND_STEP, max_step)
			var lo := maxi(0, near.max() - step)
			var hi := mini(MAX_H, near.min() + step)
			if lo > hi:
				# Only possible with the small land step. With max_step a legal value always
				# exists: left and top are both within max_step of the diagonal cell, so they
				# differ by at most 2 * max_step.
				lo = maxi(0, near.max() - max_step)
				hi = mini(MAX_H, near.min() + max_step)
			row[x] = clampi(target, lo, hi)
	_blur()
	_remove_spikes()
	_flatten_orphan_mountains()


## Height at (x, z); outside the grid is the sea floor (0).
func height(x: int, z: int) -> int:
	if x < 0 or z < 0 or x >= size or z >= size:
		return 0
	return rows[z][x]


func _place_peaks(rng: RandomNumberGenerator, count: int) -> void:
	var margin := size / 8
	var min_dist := size / 3.0
	var tries := 0
	while peaks.size() < count and tries < 200:
		tries += 1
		var x := rng.randi_range(margin, size - 1 - margin)
		var z := rng.randi_range(margin, size - 1 - margin)
		var far_enough := true
		for p in peaks:
			if Vector2(x - p.x, z - p.y).length() < min_dist:
				far_enough = false
		if far_enough:
			peaks.append(Vector3i(x, z, rng.randi_range(PEAK_MIN, MAX_H)))


## Height of the cone around the nearest planned peak (0 outside its foothills).
func _guide(x: int, z: int) -> float:
	var h := 0.0
	for p in peaks:
		h = maxf(h, p.z - PEAK_SLOPE * Vector2(x - p.x, z - p.y).length())
	return h if h >= GUIDE_FLOOR else 0.0


func _neighbours(x: int, z: int) -> Array[int]:
	var out: Array[int] = []
	for d in [Vector2i(-1, 0), Vector2i(1, 0), Vector2i(0, -1), Vector2i(0, 1)]:
		var a: int = x + d.x
		var b: int = z + d.y
		if a >= 0 and b >= 0 and a < size and b < size:
			out.append(rows[b][a])
	return out


func _near_peak(x: int, z: int, radius: float) -> bool:
	for p in peaks:
		if Vector2(x - p.x, z - p.y).length() <= radius:
			return true
	return false


## Light smoothing: each cell becomes the rounded weighted mean of itself (weight 2) and its
## 4 neighbours (weight 1). Out-of-grid neighbours repeat the edge cell, so every cell uses the
## same kernel and the step rule is kept.
func _blur() -> void:
	for _pass in SMOOTH_PASSES:
		var nxt: Array[PackedInt32Array] = []
		for z in size:
			var out := PackedInt32Array()
			out.resize(size)
			for x in size:
				var total: int = 2 * rows[z][x] + rows[z][maxi(x - 1, 0)] + rows[z][mini(x + 1, size - 1)] \
						+ rows[maxi(z - 1, 0)][x] + rows[mini(z + 1, size - 1)][x]
				out[x] = roundi(total / 6.0)
			nxt.append(out)
		rows = nxt


## A cell higher (or lower) than all its neighbours is set to the highest (lowest) neighbour.
## This keeps the step rule: such a cell is at most max_step above each neighbour, so after
## the change it differs from them by at most max_step - 1. Peaks are left alone.
func _remove_spikes() -> void:
	for _pass in 2:
		for z in size:
			for x in size:
				if _near_peak(x, z, PEAK_RADIUS - 1):
					continue
				var nb := _neighbours(x, z)
				if rows[z][x] > nb.max():
					rows[z][x] = nb.max()
				elif rows[z][x] < nb.min():
					rows[z][x] = nb.min()


## Every mountain region (cells >= MOUNTAIN) must contain a planned peak; the others are
## lowered to MOUNTAIN - 1. Their neighbours are <= MOUNTAIN - 1 and within max_step, so the
## step rule still holds.
func _flatten_orphan_mountains() -> void:
	var seen := {}
	for z in size:
		for x in size:
			if rows[z][x] < MOUNTAIN or seen.has(Vector2i(x, z)):
				continue
			var region: Array[Vector2i] = []
			var stack: Array[Vector2i] = [Vector2i(x, z)]
			seen[Vector2i(x, z)] = true
			while not stack.is_empty():
				var c: Vector2i = stack.pop_back()
				region.append(c)
				for d in [Vector2i(-1, 0), Vector2i(1, 0), Vector2i(0, -1), Vector2i(0, 1)]:
					var n: Vector2i = c + d
					if n.x >= 0 and n.y >= 0 and n.x < size and n.y < size \
							and rows[n.y][n.x] >= MOUNTAIN and not seen.has(n):
						seen[n] = true
						stack.append(n)
			var has_peak := false
			for c in region:
				if _near_peak(c.x, c.y, PEAK_RADIUS):
					has_peak = true
					break
			if not has_peak:
				for c in region:
					rows[c.y][c.x] = MOUNTAIN - 1
