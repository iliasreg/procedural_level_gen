extends SceneTree
# Scripted tour of the viewer for the recording: baseline, hill climbing, genetic algorithm,
# genetic without crossover, then the closing numbers. Driven frame by frame (--fixed-fps 60).

const FPS := 60
var f := 0
var world: Node
var caption := Label.new()
var plan := []      # [start_frame, kind, argument]
var last := 0


func _initialize() -> void:
	world = load("res://main.tscn").instantiate()
	root.add_child(world)
	var layer := CanvasLayer.new()
	layer.layer = 5
	caption.add_theme_font_size_override("font_size", 30)
	caption.add_theme_color_override("font_color", Color.WHITE)
	caption.add_theme_color_override("font_outline_color", Color.BLACK)
	caption.add_theme_constant_override("outline_size", 10)
	caption.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	caption.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	layer.add_child(caption)
	root.add_child(layer)
	caption.set_anchors_preset(Control.PRESET_BOTTOM_WIDE)
	caption.offset_left = 60.0
	caption.offset_right = -60.0
	caption.offset_top = -135.0
	caption.offset_bottom = -45.0
	caption.vertical_alignment = VERTICAL_ALIGNMENT_BOTTOM

	var t := 1   # frame 0 runs before the first render
	# 1. constructive baseline
	plan.append([t, "pick", 0]); plan.append([t, "cap", "Baseline: hand-written rules place the terrain cell by cell"])
	t += 5 * FPS
	# 2. hill climbing, played from the random noise it starts with
	plan.append([t, "start", 1]); plan.append([t, "cap", "Hill climbing: change one thing, keep it only if the score does not drop"])
	for i in 41:
		plan.append([t + 20 + i * 15, "step", 1])
	t += 20 + 41 * 15 + 2 * FPS
	# 3. genetic algorithm
	plan.append([t, "start", 2]); plan.append([t, "cap", "Genetic algorithm: 10 terrains, selection + crossover + mutation"])
	for i in 41:
		plan.append([t + 20 + i * 15, "step", 1])
	t += 20 + 41 * 15 + 2 * FPS
	# 4. genetic without crossover
	plan.append([t, "start", 3]); plan.append([t, "cap", "Same, without crossover: is mixing parents what helps?"])
	for i in 41:
		plan.append([t + 20 + i * 8, "step", 1])
	t += 20 + 41 * 8 + FPS
	# 5. closing
	plan.append([t, "pick", 1]); plan.append([t, "cap", "Both searches beat the baseline on all 10 seeds (fitness = 0.3 mix + 0.4 smooth + 0.15 isolated + 0.15 spawn)"])
	t += 5 * FPS
	last = t


func _process(_d: float) -> bool:
	f += 1
	for p in plan:
		if p[0] == f:
			match p[1]:
				"pick": world.pick(p[2])
				"start":
					world.pick(p[2])
					world.snap = 0
					world.show_current()
				"step": world.step(p[2])
				"cap": caption.text = p[2]
	return f >= last
