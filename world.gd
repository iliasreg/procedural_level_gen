extends Node3D
## Renders a 64x64 height grid as columns of blocks, from the generator picked in `algorithm`.
## Water (h <= 12), land and mountain (h >= 28) follow the classes in constructive.gd.

const Constructive := preload("res://constructive.gd")
const Wfc := preload("res://wfc.gd")
const COLORS := {
	"water": Color(0.2, 0.42, 0.85), "land": Color(0.36, 0.62, 0.25), "mountain": Color(0.95, 0.96, 1.0),
}

@export var world_seed := 1337
@export_enum("Constructive", "Wave Function Collapse") var algorithm := 0
@export var grid_size := 64
@export var max_step := 2

var cam := Camera3D.new()
var yaw := 0.0
var pitch := -0.6


func _ready() -> void:
	var env := Environment.new()
	env.background_mode = Environment.BG_COLOR
	env.background_color = Color(0.7, 0.8, 0.95)
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color(0.6, 0.6, 0.6)
	var world_env := WorldEnvironment.new()
	world_env.environment = env
	add_child(world_env)
	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-55, 35, 0)
	add_child(sun)

	var terrain: RefCounted
	if algorithm == 1:
		terrain = Wfc.new(grid_size, max_step, world_seed)
	else:
		terrain = Constructive.new(grid_size, max_step, world_seed)
	var mi := MeshInstance3D.new()
	mi.mesh = build_mesh(terrain)
	add_child(mi)

	cam.far = 500
	cam.position = Vector3(grid_size / 2.0, 70, grid_size * 1.3)
	add_child(cam)


func class_of(h: int) -> String:
	return "water" if h <= Constructive.SEA else ("mountain" if h >= Constructive.MOUNTAIN else "land")


## One column per cell: a top face at its height and side faces down to each lower neighbour.
## `t` is any generator with `size` and `height(x, z)`.
func build_mesh(t) -> ArrayMesh:
	var v := PackedVector3Array()
	var n := PackedVector3Array()
	var c := PackedColorArray()
	var sides := [Vector3i(1, 0, 0), Vector3i(-1, 0, 0), Vector3i(0, 0, 1), Vector3i(0, 0, -1)]
	for z in t.size:
		for x in t.size:
			var h: int = t.height(x, z)
			var col: Color = COLORS[class_of(h)]
			_quad(v, n, c, [Vector3(x, h + 1, z), Vector3(x + 1, h + 1, z), Vector3(x + 1, h + 1, z + 1), Vector3(x, h + 1, z + 1)], Vector3.UP, col)
			for d in sides:
				var nh: int = t.height(x + d.x, z + d.z) if (x + d.x >= 0 and z + d.z >= 0 and x + d.x < t.size and z + d.z < t.size) else 0
				if nh >= h:
					continue
				var lo := float(nh + 1)
				var hi := float(h + 1)
				var q: Array
				if d.x == 1: q = [Vector3(x + 1, lo, z), Vector3(x + 1, lo, z + 1), Vector3(x + 1, hi, z + 1), Vector3(x + 1, hi, z)]
				elif d.x == -1: q = [Vector3(x, lo, z + 1), Vector3(x, lo, z), Vector3(x, hi, z), Vector3(x, hi, z + 1)]
				elif d.z == 1: q = [Vector3(x + 1, lo, z + 1), Vector3(x, lo, z + 1), Vector3(x, hi, z + 1), Vector3(x + 1, hi, z + 1)]
				else: q = [Vector3(x, lo, z), Vector3(x + 1, lo, z), Vector3(x + 1, hi, z), Vector3(x, hi, z)]
				_quad(v, n, c, q, Vector3(d), col)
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
	mesh.surface_set_material(0, mat)
	return mesh


## Corner order is free: each triangle is flipped if needed so its front face (clockwise
## in Godot) points along the given normal.
func _quad(v: PackedVector3Array, n: PackedVector3Array, c: PackedColorArray, q: Array, normal: Vector3, col: Color) -> void:
	for tri in [[0, 1, 2], [0, 2, 3]]:
		var a: Vector3 = q[tri[0]]
		var b: Vector3 = q[tri[1]]
		var d: Vector3 = q[tri[2]]
		if (b - a).cross(d - a).dot(normal) > 0.0:   # counter-clockwise from outside: swap
			var tmp := b
			b = d
			d = tmp
		for p in [a, b, d]:
			v.append(p)
			n.append(normal)
			c.append(col)


func _process(delta: float) -> void:
	cam.rotation = Vector3(pitch, yaw, 0)
	var dir := Vector3.ZERO
	var b := cam.global_transform.basis
	if Input.is_key_pressed(KEY_W): dir -= b.z
	if Input.is_key_pressed(KEY_S): dir += b.z
	if Input.is_key_pressed(KEY_A): dir -= b.x
	if Input.is_key_pressed(KEY_D): dir += b.x
	if Input.is_key_pressed(KEY_SPACE): dir += Vector3.UP
	if Input.is_key_pressed(KEY_SHIFT): dir -= Vector3.UP
	cam.position += dir.normalized() * 25.0 * delta


func _unhandled_input(e: InputEvent) -> void:
	if e is InputEventMouseButton and e.pressed:
		Input.mouse_mode = Input.MOUSE_MODE_CAPTURED
	elif e is InputEventMouseMotion and Input.mouse_mode == Input.MOUSE_MODE_CAPTURED:
		yaw -= e.relative.x * 0.003
		pitch = clampf(pitch - e.relative.y * 0.003, -1.5, 1.5)
	elif e is InputEventKey and e.pressed and e.keycode == KEY_ESCAPE:
		Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
