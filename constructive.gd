extends RefCounted
## Constructive terrain baseline (rule-based, no noise, no search).
## Port of algorithms/constructive.py: the grid is filled cell by cell, row by row,
## using only the left and top cells already placed.

const MAX_H := 40
const SEA := 12        # height <= SEA is water
const MOUNTAIN := 28   # height >= MOUNTAIN is mountain
const MID := 18        # heights are pulled back toward this value

var size: int
var rows: Array[PackedInt32Array] = []


func _init(grid_size: int, max_step: int, seed_value: int) -> void:
	size = grid_size
	var rng := RandomNumberGenerator.new()
	rng.seed = seed_value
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
			# Legal range: within max_step of every placed neighbour. It is never empty,
			# because left and top are both within max_step of the diagonal cell.
			var lo := maxi(0, near.max() - max_step)
			var hi := mini(MAX_H, near.min() + max_step)
			var mean := float(near.reduce(func(a, b): return a + b)) / near.size()
			var target := roundi(mean) + rng.randi_range(-1, 1)   # follow neighbours, drift -1/0/+1
			if rng.randf() < 0.08:
				target += int(signf(MID - mean))                  # pull toward MID
			row[x] = clampi(target, lo, hi)


## Height at (x, z); outside the grid is the sea floor (0).
func height(x: int, z: int) -> int:
	if x < 0 or z < 0 or x >= size or z >= size:
		return 0
	return rows[z][x]
