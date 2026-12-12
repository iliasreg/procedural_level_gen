extends Node3D
## Viewer for the terrain algorithms: shows a height grid as lit block columns with water,
## a stats panel and a fitness-over-evaluations chart.
## Keys 1-4 pick an algorithm from data/search_results.json (made by algorithms/search.py),
## Left/Right scrub through the saved snapshots of its run, P plays the run,
## 5 shows the Wave Function Collapse generator, scored on the same seeds (a single terrain, no
## search, so it is a flat line on the chart like the baseline).
## 0 / 9 show the Godot ports of the constructive / WFC generators (settings below).
## The chart shows the mean over all seeds with a shaded band for the spread; the terrain is one
## showcase seed (the median one).
## The camera orbits the terrain; C toggles that, and WASD / click switch to free flight.

const Constructive := preload("res://constructive.gd")
const Wfc := preload("res://wfc.gd")
const RESULTS := "res://data/search_results.json"
const NAMES := {"constructive": "Constructive", "hill_climbing": "Hill climbing", "genetic": "Genetic algorithm", "genetic_no_crossover": "Genetic, no crossover", "wfc": "Wave Function Collapse"}
const BLURBS := {
	"constructive": "hand-written rules, one cell after the other",
	"hill_climbing": "nudge one cell, keep it unless the score drops",
	"genetic": "10 terrains: selection, crossover, mutation",
	"genetic_no_crossover": "same, but children are mutated clones",
	"wfc": "tiles collapse one by one, neighbours must fit",
}
const ALGO_COLORS := {
	"constructive": Color(0.45, 0.85, 0.78), "hill_climbing": Color(1.0, 0.66, 0.2), "genetic": Color(0.74, 0.54, 1.0),
	"genetic_no_crossover": Color(0.95, 0.45, 0.65), "wfc": Color(0.55, 0.8, 1.0),
}
const TERM_LABELS := {
	"proportions": "water / land / mountain mix", "smooth": "smooth slopes",
	"isolated": "no isolated cells", "spawn": "flat spawn area",
}

# Terrain palette (sRGB)
const SAND := Color(0.87, 0.8, 0.55)
const SEABED := Color(0.72, 0.66, 0.46)
const GRASS_LOW := Color(0.5, 0.75, 0.3)
const GRASS_HIGH := Color(0.26, 0.5, 0.2)
const ROCK := Color(0.5, 0.5, 0.54)
const SNOW := Color(0.96, 0.97, 1.0)
const DIRT := Color(0.45, 0.32, 0.2)
const STONE := Color(0.34, 0.34, 0.38)

@export var world_seed := 500
@export var grid_size := 128
@export var max_step := 2

var cam := Camera3D.new()
var mesh_node := MeshInstance3D.new()
var water_node := MeshInstance3D.new()

var results := {}          # algorithm key -> Array of snapshots {evals, fitness, terms, grid}
var order := ["constructive", "hill_climbing", "genetic", "genetic_no_crossover", "wfc"]
var summary := {}           # algorithm key -> mean/std/final over all seeds
var curves := {}            # algorithm key -> {mean: [...], std: [...]} over all seeds
var showcase_seed := 0
var seed_count := 0
var algo := 1               # index into order; -1 = Godot constructive port, -2 = Godot WFC port
var snap := 0
var playing := false
var play_timer := 0.0

var orbit := true
var azimuth := 0.6
var radius := 100.0
var target := Vector3.ZERO
var yaw := 0.0
var pitch := -0.7

var title_l := Label.new()
var blurb_l := Label.new()
var fit_l := Label.new()
var base_l := Label.new()
var sub_l := Label.new()
var avg_l := Label.new()
var hint_l := Label.new()
var info_box := VBoxContainer.new()
var term_rows := {}         # term key -> {"bar": ProgressBar, "fill": StyleBoxFlat, "value": Label}
var chart := Control.new()
var chart_panel := PanelContainer.new()
var chart_range := Vector3(0.3, 0.9, 200000.0)   # y min, y max, x max (evaluations)


func _ready() -> void:
	_build_environment()
	add_child(mesh_node)
	var plane := PlaneMesh.new()
	water_node.mesh = plane
	var water := StandardMaterial3D.new()
	water.albedo_color = Color(0.1, 0.36, 0.78, 0.55)
	water.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	water.roughness = 0.08
	water.metallic_specular = 0.8
	water_node.material_override = water
	water_node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(water_node)
	cam.far = 800
	cam.fov = 58
	add_child(cam)
	_build_hud()

	if FileAccess.file_exists(RESULTS):
		var data = JSON.parse_string(FileAccess.get_file_as_string(RESULTS))
		results = data["results"]
		summary = data["summary"]
		curves = data["curves"]
		showcase_seed = int(data["showcase_seed"])
		seed_count = int(data["seeds"].size())
		chart_range.z = float(data["evals"])
		_compute_chart_range()
	else:
		algo = -1   # no results file yet: run algorithms/search.py
	pick(algo)      # opens on the finished result of the default algorithm


# ---------------------------------------------------------------- scene

func _build_environment() -> void:
	var sky_mat := ProceduralSkyMaterial.new()
	sky_mat.sky_top_color = Color(0.28, 0.5, 0.84)
	sky_mat.sky_horizon_color = Color(0.74, 0.85, 0.95)
	sky_mat.ground_horizon_color = Color(0.74, 0.85, 0.95)
	sky_mat.ground_bottom_color = Color(0.42, 0.52, 0.66)
	var sky := Sky.new()
	sky.sky_material = sky_mat
	var env := Environment.new()
	env.background_mode = Environment.BG_SKY
	env.sky = sky
	env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	env.ambient_light_energy = 0.8
	env.ssao_enabled = true
	env.ssao_radius = 1.6
	env.ssao_intensity = 2.0
	var world_env := WorldEnvironment.new()
	world_env.environment = env
	add_child(world_env)
	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-48, 32, 0)
	sun.light_energy = 1.25
	sun.shadow_enabled = true
	sun.directional_shadow_max_distance = 400.0
	add_child(sun)


func snapshots() -> Array:
	return results[order[algo]]


func current_rows() -> Array:
	if algo == -1:
		return Constructive.new(grid_size, max_step, world_seed).rows
	if algo == -2:
		return Wfc.new(grid_size, max_step, world_seed).rows
	return snapshots()[snap]["grid"]


func show_current() -> void:
	var rows := current_rows()
	var n := rows.size()
	mesh_node.mesh = build_mesh(rows, n)
	(water_node.mesh as PlaneMesh).size = Vector2(n, n)
	water_node.position = Vector3(n / 2.0, Constructive.SEA + 1.1, n / 2.0)
	target = Vector3(n / 2.0, 12.0, n / 2.0)
	radius = n * 1.5
	update_hud()
	chart.queue_redraw()
	if orbit:
		place_orbit()


# ---------------------------------------------------------------- terrain mesh

func top_color(h: int, x: int, z: int) -> Color:
	var col: Color
	if h <= Constructive.SEA:
		col = SEABED.lerp(Color(0.3, 0.36, 0.42), clampf((Constructive.SEA - h) / 12.0, 0.0, 1.0))
	elif h <= Constructive.SEA + 2:
		col = SAND
	elif h < Constructive.MOUNTAIN:
		col = GRASS_LOW.lerp(GRASS_HIGH, clampf((h - Constructive.SEA - 2) / float(Constructive.MOUNTAIN - Constructive.SEA - 3), 0.0, 1.0))
	else:
		var t := clampf((h - Constructive.MOUNTAIN) / float(Constructive.MAX_H - Constructive.MOUNTAIN - 2), 0.0, 1.0)
		col = ROCK.lerp(SNOW, smoothstep(0.4, 0.9, t))
	var j := 0.93 + 0.07 * float(posmod(hash(Vector2i(x, z)), 100)) / 100.0   # per-block variation
	return Color(col.r * j, col.g * j, col.b * j)


## One column per cell. Sides are split in two: the top block takes the surface colour (darker),
## everything below fades from dirt (or rock) to stone.
func build_mesh(rows: Array, size: int) -> ArrayMesh:
	var v := PackedVector3Array()
	var n := PackedVector3Array()
	var c := PackedColorArray()
	var sides := [Vector3i(1, 0, 0), Vector3i(-1, 0, 0), Vector3i(0, 0, 1), Vector3i(0, 0, -1)]
	for z in size:
		for x in size:
			var h := int(rows[z][x])
			var top := top_color(h, x, z)
			var y := float(h + 1)
			_quad(v, n, c, [Vector3(x, y, z), Vector3(x + 1, y, z), Vector3(x + 1, y, z + 1), Vector3(x, y, z + 1)],
				Vector3.UP, [top, top, top, top])
			var upper := top.darkened(0.22)
			var mid := ROCK.darkened(0.15) if h >= Constructive.MOUNTAIN else (SAND.darkened(0.3) if h <= Constructive.SEA + 2 else DIRT)
			for d in sides:
				var nx: int = x + d.x
				var nz: int = z + d.z
				var nh := int(rows[nz][nx]) if (nx >= 0 and nz >= 0 and nx < size and nz < size) else -1
				if nh >= h:
					continue
				var hi := float(h + 1)
				var lo := float(nh + 1)
				var sp := _side_corners(x, z, d, hi, hi - 1.0)
				_quad(v, n, c, sp, Vector3(d), [upper, upper, upper, upper])
				if lo < hi - 1.0:
					var lp := _side_corners(x, z, d, hi - 1.0, lo)
					_quad(v, n, c, lp, Vector3(d), [mid, mid, STONE, STONE])
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = v
	arrays[Mesh.ARRAY_NORMAL] = n
	arrays[Mesh.ARRAY_COLOR] = c
	var mesh := ArrayMesh.new()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
	var mat := StandardMaterial3D.new()
	mat.vertex_color_use_as_albedo = true
	mat.vertex_color_is_srgb = true
	mat.roughness = 0.95
	mesh.surface_set_material(0, mat)
	return mesh


## Corners of a vertical wall on side d of cell (x, z), from y_top down to y_bottom,
## ordered top-left, top-right, bottom-right, bottom-left (viewed from outside is not required).
func _side_corners(x: int, z: int, d: Vector3i, y_top: float, y_bottom: float) -> Array:
	var a: Vector3
	var b: Vector3
	if d.x == 1:
		a = Vector3(x + 1, 0, z); b = Vector3(x + 1, 0, z + 1)
	elif d.x == -1:
		a = Vector3(x, 0, z + 1); b = Vector3(x, 0, z)
	elif d.z == 1:
		a = Vector3(x + 1, 0, z + 1); b = Vector3(x, 0, z + 1)
	else:
		a = Vector3(x, 0, z); b = Vector3(x + 1, 0, z)
	# Corner order matches the colour order used by callers: top, top, bottom, bottom.
	return [Vector3(a.x, y_top, a.z), Vector3(b.x, y_top, b.z), Vector3(b.x, y_bottom, b.z), Vector3(a.x, y_bottom, a.z)]


## Corner order is free: the triangles are flipped if needed so the front face (clockwise
## in Godot) points along the given normal.
func _quad(v: PackedVector3Array, n: PackedVector3Array, c: PackedColorArray, p: Array, normal: Vector3, cols: Array) -> void:
	var idx := [0, 1, 2, 0, 2, 3]
	if (p[1] - p[0]).cross(p[2] - p[0]).dot(normal) > 0.0:   # counter-clockwise from outside
		idx = [0, 2, 1, 0, 3, 2]
	for k in idx:
		v.append(p[k])
		n.append(normal)
		c.append(cols[k])


# ---------------------------------------------------------------- HUD

func _box(color: Color, radius: int, margin: int) -> StyleBoxFlat:
	var s := StyleBoxFlat.new()
	s.bg_color = color
	s.set_corner_radius_all(radius)
	s.set_content_margin_all(margin)
	return s


func _small(label: Label, size: int, color := Color(1, 1, 1, 0.7)) -> void:
	label.add_theme_font_size_override("font_size", size)
	label.add_theme_color_override("font_color", color)


func _build_hud() -> void:
	var layer := CanvasLayer.new()
	add_child(layer)

	var panel := PanelContainer.new()
	panel.position = Vector2(16, 16)
	panel.add_theme_stylebox_override("panel", _box(Color(0.06, 0.08, 0.12, 0.85), 12, 16))
	layer.add_child(panel)
	info_box.add_theme_constant_override("separation", 6)
	info_box.custom_minimum_size = Vector2(340, 0)
	panel.add_child(info_box)

	title_l.add_theme_font_size_override("font_size", 26)
	info_box.add_child(title_l)
	_small(blurb_l, 13)
	info_box.add_child(blurb_l)
	info_box.add_child(HSeparator.new())

	fit_l.add_theme_font_size_override("font_size", 46)
	info_box.add_child(fit_l)
	_small(base_l, 14)
	info_box.add_child(base_l)
	_small(sub_l, 13, Color(1, 1, 1, 0.5))
	info_box.add_child(sub_l)
	_small(avg_l, 15, Color(1, 1, 1, 0.92))
	info_box.add_child(avg_l)

	for key in TERM_LABELS:
		var row := HBoxContainer.new()
		row.add_theme_constant_override("separation", 8)
		var name_l := Label.new()
		name_l.text = TERM_LABELS[key]
		name_l.custom_minimum_size = Vector2(185, 0)
		_small(name_l, 14, Color(1, 1, 1, 0.85))
		row.add_child(name_l)
		var bar := ProgressBar.new()
		bar.min_value = 0.0
		bar.max_value = 1.0
		bar.show_percentage = false
		bar.custom_minimum_size = Vector2(90, 10)
		bar.size_flags_vertical = Control.SIZE_SHRINK_CENTER
		var fill := _box(Color.WHITE, 4, 0)
		bar.add_theme_stylebox_override("background", _box(Color(1, 1, 1, 0.12), 4, 0))
		bar.add_theme_stylebox_override("fill", fill)
		row.add_child(bar)
		var value_l := Label.new()
		value_l.custom_minimum_size = Vector2(34, 0)
		value_l.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
		_small(value_l, 14)
		row.add_child(value_l)
		info_box.add_child(row)
		term_rows[key] = {"row": row, "bar": bar, "fill": fill, "value": value_l}

	var legend := HBoxContainer.new()
	legend.add_theme_constant_override("separation", 6)
	for item in [["water", Color(0.1, 0.36, 0.78)], ["land", GRASS_LOW], ["mountain", ROCK]]:
		var swatch := ColorRect.new()
		swatch.color = item[1]
		swatch.custom_minimum_size = Vector2(12, 12)
		swatch.size_flags_vertical = Control.SIZE_SHRINK_CENTER
		legend.add_child(swatch)
		var l := Label.new()
		l.text = item[0] + "   "
		_small(l, 13)
		legend.add_child(l)
	info_box.add_child(legend)

	chart.custom_minimum_size = Vector2(430, 240)
	chart.draw.connect(_draw_chart)
	chart_panel.add_theme_stylebox_override("panel", _box(Color(0.06, 0.08, 0.12, 0.85), 12, 12))
	chart_panel.add_child(chart)
	layer.add_child(chart_panel)
	chart_panel.set_anchors_and_offsets_preset(Control.PRESET_TOP_RIGHT, Control.PRESET_MODE_MINSIZE, 16)

	hint_l.add_theme_font_size_override("font_size", 14)
	hint_l.add_theme_color_override("font_outline_color", Color(0, 0, 0, 0.8))
	hint_l.add_theme_constant_override("outline_size", 6)
	layer.add_child(hint_l)
	hint_l.set_anchors_and_offsets_preset(Control.PRESET_BOTTOM_LEFT, Control.PRESET_MODE_MINSIZE, 16)


func rows_total() -> int:
	return int(results["wfc"][-1]["evals"])


func commas(value: int) -> String:
	var s := str(value)
	var out := ""
	for i in s.length():
		if i > 0 and (s.length() - i) % 3 == 0:
			out += ","
		out += s[i]
	return out


func update_hud() -> void:
	var has := algo >= 0
	for key in term_rows:
		term_rows[key]["row"].visible = has
	fit_l.visible = has
	base_l.visible = has
	avg_l.visible = has and order[algo] != "constructive"
	chart_panel.visible = has
	if has:
		var key: String = order[algo]
		var s: Dictionary = snapshots()[snap]
		title_l.text = NAMES[key]
		title_l.add_theme_color_override("font_color", ALGO_COLORS[key])
		blurb_l.text = BLURBS[key]
		fit_l.text = "%.3f" % s["fitness"]
		var base: float = results["constructive"][0]["fitness"]
		base_l.text = "fitness of this run   (baseline %.3f)" % base
		if key == "constructive":
			base_l.text = "fitness of this terrain"
		elif key == "wfc":
			base_l.text = "fitness of this terrain   (baseline %.3f)" % base
		sub_l.text = "seed %d  ·  snapshot %d of %d  ·  %s evaluations" % [showcase_seed, snap + 1, snapshots().size(), commas(int(s["evals"]))]
		if key == "wfc":   # a replay of the collapse, not a search
			sub_l.text = "seed %d  ·  snapshot %d of %d  ·  %s of %s cells decided" % [showcase_seed, snap + 1, snapshots().size(), commas(int(s["evals"])), commas(rows_total())]
		if summary.has(key):
			var sm: Dictionary = summary[key]
			avg_l.text = "over %d seeds:  %.3f ± %.3f" % [seed_count, float(sm["mean"]), float(sm["std"])]
			if sm.has("beats_baseline"):
				avg_l.text += "   (beats baseline %d/%d)" % [int(sm["beats_baseline"]), seed_count]
		for t in term_rows:
			var val: float = s["terms"][t]
			term_rows[t]["bar"].value = val
			term_rows[t]["fill"].bg_color = Color(0.92, 0.38, 0.3).lerp(Color(0.38, 0.82, 0.5), val)
			term_rows[t]["value"].text = "%.2f" % val
	else:
		var port: String = "constructive" if algo == -1 else "wfc"
		title_l.text = NAMES[port] + " (Godot port)"
		title_l.add_theme_color_override("font_color", ALGO_COLORS[port])
		blurb_l.text = BLURBS[port]
		sub_l.text = "seed %d  ·  %d x %d cells" % [world_seed, grid_size, grid_size]
	hint_l.text = "[1] constructive  [2] hill climbing  [3] genetic  [4] no crossover  [5] WFC  [0] [9] Godot ports     [Left/Right] step  [P] play%s     [C] orbit%s  [WASD Space Shift] fly  [click] look  [Esc] release" % [
		" (on)" if playing else "", " (on)" if orbit else ""]


func _compute_chart_range() -> void:
	var lo := 1.0
	var hi := 0.0
	for key in curves:
		var m = curves[key]["mean"]
		var sd = curves[key]["std"]
		if m is Array:
			for i in m.size():
				lo = minf(lo, float(m[i]) - float(sd[i]))
				hi = maxf(hi, float(m[i]) + float(sd[i]))
		else:
			lo = minf(lo, float(m))
			hi = maxf(hi, float(m))
	chart_range.x = floorf(lo * 10.0) / 10.0
	chart_range.y = ceilf(hi * 10.0) / 10.0 + 0.05


func _draw_chart() -> void:
	if results.is_empty():
		return
	var font := ThemeDB.fallback_font
	var sz := chart.size
	var plot := Rect2(40, 34, sz.x - 52, sz.y - 34 - 28)
	var white := Color(1, 1, 1, 0.75)
	chart.draw_string(font, Vector2(0, 14), "Fitness over evaluations  (mean of %d seeds, band = spread)" % seed_count, HORIZONTAL_ALIGNMENT_LEFT, -1, 14, Color.WHITE)
	var y_of := func(f: float) -> float: return plot.end.y - (f - chart_range.x) / (chart_range.y - chart_range.x) * plot.size.y
	var f := ceilf(chart_range.x * 10.0) / 10.0
	while f <= chart_range.y:
		var yy: float = y_of.call(f)
		chart.draw_line(Vector2(plot.position.x, yy), Vector2(plot.end.x, yy), Color(1, 1, 1, 0.1), 1.0)
		chart.draw_string(font, Vector2(4, yy + 4), "%.1f" % f, HORIZONTAL_ALIGNMENT_LEFT, -1, 12, white)
		f += 0.1
	chart.draw_string(font, Vector2(plot.position.x, sz.y - 6), "0", HORIZONTAL_ALIGNMENT_LEFT, -1, 12, white)
	chart.draw_string(font, Vector2(plot.end.x - 70, sz.y - 6), "%s evals" % commas(int(chart_range.z)), HORIZONTAL_ALIGNMENT_LEFT, -1, 12, white)

	for key in ["constructive", "wfc"]:   # no search, so a dashed line at the mean score
		var by: float = y_of.call(float(curves[key]["mean"]))
		var xx := plot.position.x
		while xx < plot.end.x:
			chart.draw_line(Vector2(xx, by), Vector2(minf(xx + 6.0, plot.end.x), by), ALGO_COLORS[key], 1.5)
			xx += 11.0
	var lx := plot.position.x
	for key in order:
		chart.draw_rect(Rect2(lx, 22, 10, 10), ALGO_COLORS[key])
		var label: String = "baseline" if key == "constructive" else NAMES[key].replace("Genetic algorithm", "Genetic").replace("Genetic, no crossover", "No crossover").replace("Hill climbing", "Hill climb").replace("Wave Function Collapse", "WFC")
		chart.draw_string(font, Vector2(lx + 14, 31), label, HORIZONTAL_ALIGNMENT_LEFT, -1, 12, white)
		lx += 14.0 + font.get_string_size(label, HORIZONTAL_ALIGNMENT_LEFT, -1, 12).x + 12.0
	for key in ["genetic_no_crossover", "genetic", "hill_climbing"]:
		var m: Array = curves[key]["mean"]
		var sd: Array = curves[key]["std"]
		var upper := PackedVector2Array()
		var lower := PackedVector2Array()
		var line := PackedVector2Array()
		for i in m.size():
			var px := plot.position.x + float(i) / (m.size() - 1) * plot.size.x
			upper.append(Vector2(px, y_of.call(float(m[i]) + float(sd[i]))))
			lower.append(Vector2(px, y_of.call(float(m[i]) - float(sd[i]))))
			line.append(Vector2(px, y_of.call(float(m[i]))))
		lower.reverse()
		var band: Color = ALGO_COLORS[key]
		band.a = 0.16
		chart.draw_colored_polygon(upper + lower, band)
		chart.draw_polyline(line, ALGO_COLORS[key], 2.5, true)
	# marker for the snapshot on screen: the showcase seed's own score at this point
	if algo >= 0 and order[algo] != "constructive" and order[algo] != "wfc":
		var s: Dictionary = snapshots()[snap]
		var p := Vector2(plot.position.x + float(s["evals"]) / chart_range.z * plot.size.x, y_of.call(float(s["fitness"])))
		chart.draw_line(Vector2(p.x, plot.position.y), Vector2(p.x, plot.end.y), Color(1, 1, 1, 0.35), 1.0)
		chart.draw_circle(p, 5.0, Color.WHITE)
		chart.draw_circle(p, 3.5, ALGO_COLORS[order[algo]])


# ---------------------------------------------------------------- camera and input

func place_orbit() -> void:
	var elev := 0.72
	cam.position = target + radius * Vector3(cos(elev) * sin(azimuth), sin(elev), cos(elev) * cos(azimuth))
	cam.look_at(target, Vector3.UP)


func set_orbit(on: bool) -> void:
	orbit = on
	if on:
		place_orbit()
	else:
		yaw = cam.rotation.y
		pitch = cam.rotation.x
	update_hud()


func pick(i: int) -> void:
	if i >= 0 and results.is_empty():
		return
	algo = i
	snap = snapshots().size() - 1 if i >= 0 else 0   # open on the finished result
	show_current()


func step(d: int) -> void:
	if algo < 0:
		return
	snap = clampi(snap + d, 0, snapshots().size() - 1)
	show_current()


func _process(delta: float) -> void:
	if playing and algo >= 0:
		play_timer += delta
		if play_timer > 0.25:
			play_timer = 0.0
			snap = 0 if snap >= snapshots().size() - 1 else snap + 1
			show_current()
	var dir := Vector3.ZERO
	var b := cam.global_transform.basis
	if Input.is_key_pressed(KEY_W): dir -= b.z
	if Input.is_key_pressed(KEY_S): dir += b.z
	if Input.is_key_pressed(KEY_A): dir -= b.x
	if Input.is_key_pressed(KEY_D): dir += b.x
	if Input.is_key_pressed(KEY_SPACE): dir += Vector3.UP
	if Input.is_key_pressed(KEY_SHIFT): dir -= Vector3.UP
	if orbit and dir != Vector3.ZERO:
		set_orbit(false)
	if orbit:
		azimuth += delta * 0.1
		place_orbit()
	else:
		cam.rotation = Vector3(pitch, yaw, 0)
		cam.position += dir.normalized() * 30.0 * delta


func _unhandled_input(e: InputEvent) -> void:
	if e is InputEventMouseButton and e.pressed:
		Input.mouse_mode = Input.MOUSE_MODE_CAPTURED
		if orbit:
			set_orbit(false)
	elif e is InputEventMouseMotion and Input.mouse_mode == Input.MOUSE_MODE_CAPTURED and not orbit:
		yaw -= e.relative.x * 0.003
		pitch = clampf(pitch - e.relative.y * 0.003, -1.5, 1.5)
	elif e is InputEventKey and e.pressed and not e.echo:
		# Digits by physical position, so the number row works on AZERTY too (where an
		# unshifted 1 types "&"); the numpad works as well.
		var key: int = e.keycode
		if e.physical_keycode >= KEY_0 and e.physical_keycode <= KEY_9:
			key = e.physical_keycode
		elif e.physical_keycode >= KEY_KP_0 and e.physical_keycode <= KEY_KP_9:
			key = e.physical_keycode - KEY_KP_0 + KEY_0
		match key:
			KEY_ESCAPE: Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
			KEY_0: pick(-1)
			KEY_1: pick(0)
			KEY_2: pick(1)
			KEY_3: pick(2)
			KEY_4: pick(3)
			KEY_5: pick(4)
			KEY_9: pick(-2)
			KEY_LEFT: step(-1)
			KEY_RIGHT: step(1)
			KEY_C: set_orbit(not orbit)
			KEY_P:
				playing = not playing
				update_hud()
