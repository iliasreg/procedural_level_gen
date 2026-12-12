extends RefCounted
## Wave Function Collapse terrain (simple tiled model). Port of algorithms/wfc.py.
##  Every cell starts with all 8 terrain tiles possible. Neighbouring cells must hold the same
##  tile or tiles one level apart (deep water - water - shore - ... - mountain - peak).
##  1. observe: pick an undecided cell with the fewest possible tiles (lowest entropy);
##  2. collapse: choose one of its tiles by weight (bonus for tiles already next to it, and a
##     balance factor so no tile takes over the map);
##  3. propagate: remove tiles that no longer fit from the neighbours, outward, until stable.
##  Tiles then become heights: base height per tile, blur, spike/pit removal and a step-rule
##  pass. Cells at or below SEA are the sea floor (drawn as rock under flat water by world.gd).

const MAX_H := 40
const SEA := 12
const MOUNTAIN := 28

const BASE := [4, 8, 13, 15, 17, 21, 28, 35]               # deep, water, shore, plain, meadow, hill, mountain, peak
const WEIGHT := [1.0, 2.0, 2.0, 4.0, 3.0, 2.0, 1.5, 0.8]
const N := 8
const ALL := (1 << N) - 1
const SAME_BONUS := 10.0    # weight multiplier for each decided neighbour holding the same tile
const SMOOTH_PASSES := 5
const DIRS := [Vector2i(-1, 0), Vector2i(1, 0), Vector2i(0, -1), Vector2i(0, 1)]

var size: int
var rows: Array[PackedInt32Array] = []
var _share: Array[float] = []
var _compat: Array[int] = []


func _init(grid_size: int, max_step: int, seed_value: int) -> void:
	size = grid_size
	var total := 0.0
	for w in WEIGHT:
		total += w
	for t in N:
		_share.append(WEIGHT[t] / total)
		var m := 0
		for u in [t - 1, t, t + 1]:
			if u >= 0 and u < N:
				m |= 1 << u
		_compat.append(m)
	var rng := RandomNumberGenerator.new()
	rng.seed = seed_value
	var tiles := _collapse(rng)
	while tiles.is_empty():   # restart on contradiction (rare with these rules)
		tiles = _collapse(rng)
	_to_heights(tiles, max_step)


## Height at (x, z); outside the grid is the sea floor (0).
func height(x: int, z: int) -> int:
	if x < 0 or z < 0 or x >= size or z >= size:
		return 0
	return rows[z][x]


static func _count(mask: int) -> int:
	var c := 0
	while mask:
		c += mask & 1
		mask >>= 1
	return c


func _inside(c: Vector2i) -> bool:
	return c.x >= 0 and c.y >= 0 and c.x < size and c.y < size


## Runs WFC once. Returns the tile index per cell (z * size + x), or [] on a contradiction.
func _collapse(rng: RandomNumberGenerator) -> PackedInt32Array:
	var wave := PackedInt32Array()
	wave.resize(size * size)
	wave.fill(ALL)
	# Buckets by number of possible tiles. An undecided cell always has an entry in the bucket
	# of its current count; older entries go stale and are skipped when taken out.
	var buckets := []
	for n in N + 1:
		buckets.append(PackedInt32Array())
	for i in size * size:
		buckets[N].append(i)
	var used := []
	used.resize(N)
	used.fill(0)
	var done := 0
	while true:
		# 1. observe
		var cell := -1
		for n in range(2, N + 1):
			var b: PackedInt32Array = buckets[n]
			while not b.is_empty():
				var i := rng.randi_range(0, b.size() - 1)
				var c := b[i]
				b[i] = b[b.size() - 1]
				b.resize(b.size() - 1)
				if _count(wave[c]) == n:
					cell = c
					break
			buckets[n] = b
			if cell >= 0:
				break
		if cell < 0:   # every cell is down to one tile
			break
		var pos := Vector2i(cell % size, cell / size)
		# 2. collapse
		var options: Array[int] = []
		var weights := PackedFloat32Array()
		for t in N:
			if not (wave[cell] >> t & 1):
				continue
			var w: float = WEIGHT[t] * (_share[t] * done + 1.0) / (used[t] + 1.0)
			for d in DIRS:
				var nb: Vector2i = pos + d
				if _inside(nb) and wave[nb.y * size + nb.x] == 1 << t:
					w *= SAME_BONUS
			options.append(t)
			weights.append(w)
		var pick := options[rng.rand_weighted(weights)]
		wave[cell] = 1 << pick
		used[pick] += 1
		done += 1
		# 3. propagate
		var stack: Array[int] = [cell]
		while not stack.is_empty():
			var c: int = stack.pop_back()
			var allowed := 0
			for t in N:
				if wave[c] >> t & 1:
					allowed |= _compat[t]
			for d in DIRS:
				var nb: Vector2i = Vector2i(c % size, c / size) + d
				if not _inside(nb):
					continue
				var j := nb.y * size + nb.x
				var new := wave[j] & allowed
				if new == wave[j]:
					continue
				if new == 0:
					return PackedInt32Array()
				wave[j] = new
				var cnt := _count(new)
				if cnt > 1:
					buckets[cnt].append(j)
				stack.append(j)
	var tiles := PackedInt32Array()
	tiles.resize(size * size)
	for i in size * size:
		var t := 0
		while not (wave[i] >> t & 1):
			t += 1
		tiles[i] = t
	return tiles


func _to_heights(tiles: PackedInt32Array, max_step: int) -> void:
	var g := PackedFloat32Array()
	g.resize(size * size)
	for i in size * size:
		g[i] = BASE[tiles[i]]
	for _pass in SMOOTH_PASSES:   # same kernel as the constructive blur
		var nxt := PackedFloat32Array()
		nxt.resize(size * size)
		for z in size:
			for x in size:
				nxt[z * size + x] = (2.0 * g[z * size + x] + g[z * size + maxi(x - 1, 0)] + g[z * size + mini(x + 1, size - 1)]
						+ g[maxi(z - 1, 0) * size + x] + g[mini(z + 1, size - 1) * size + x]) / 6.0
		g = nxt
	for z in size:
		var row := PackedInt32Array()
		row.resize(size)
		for x in size:
			row[x] = clampi(roundi(g[z * size + x]), 0, MAX_H)
		rows.append(row)
	# Spikes and pits: a cell higher (lower) than all 4 neighbours drops (rises) to the closest one.
	for _pass in 2:
		for z in size:
			for x in size:
				var lo := MAX_H
				var hi := 0
				for d in DIRS:
					var nb: Vector2i = Vector2i(x, z) + d
					if _inside(nb):
						lo = mini(lo, rows[nb.y][nb.x])
						hi = maxi(hi, rows[nb.y][nb.x])
				rows[z][x] = clampi(rows[z][x], lo, hi)
	# Step rule: lower every cell to at most max_step above its lowest neighbour, until stable.
	var changed := true
	while changed:
		changed = false
		for z in size:
			for x in size:
				var cap := MAX_H
				for d in DIRS:
					var nb: Vector2i = Vector2i(x, z) + d
					if _inside(nb):
						cap = mini(cap, rows[nb.y][nb.x] + max_step)
				if rows[z][x] > cap:
					rows[z][x] = cap
					changed = true
