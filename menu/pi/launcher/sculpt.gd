extends RefCounted
## Builds a mesh out of flat pieces: boxes, and outlines pushed out into slabs with a
## bevelled edge.
##
## Every face has one normal and one colour, so the shelf's shader (shelf.gd) gives it
## one tone, as an early 3D console drew its polygons. A piece is given in the mesh's
## own space, or in `at`'s when that is set: a detail drawn once and placed many times.
## Colours are plain sRGB; the shader makes them linear.

## Where the next pieces go: each point is moved by this before it is kept.
var at := Transform3D.IDENTITY

var _points := PackedVector3Array()
var _normals := PackedVector3Array()
var _colours := PackedColorArray()
var _uvs := PackedVector2Array()


## A triangle, its corners anticlockwise as seen from outside. The uvs are for a face
## that carries a picture.
func tri(a: Vector3, b: Vector3, c: Vector3, colour: Color,
		ua := Vector2.ZERO, ub := Vector2.ZERO, uc := Vector2.ZERO) -> void:
	a = at * a
	b = at * b
	c = at * c
	var normal := (b - a).cross(c - a).normalized()
	# Godot's front faces wind clockwise: a, c, b.
	_points.append(a)
	_points.append(c)
	_points.append(b)
	_uvs.append(ua)
	_uvs.append(uc)
	_uvs.append(ub)
	for k in 3:
		_normals.append(normal)
		_colours.append(colour)


## A flat four-sided face, its corners anticlockwise as seen from outside.
func quad(a: Vector3, b: Vector3, c: Vector3, d: Vector3, colour: Color) -> void:
	tri(a, b, c, colour)
	tri(a, c, d, colour)


## The same, carrying a picture: `a` is its bottom left, and the picture fills it.
func picture(a: Vector3, b: Vector3, c: Vector3, d: Vector3, colour := Color.WHITE) -> void:
	tri(a, b, c, colour, Vector2(0, 1), Vector2(1, 1), Vector2(1, 0))
	tri(a, c, d, colour, Vector2(0, 1), Vector2(1, 0), Vector2(0, 0))


func box(centre: Vector3, size: Vector3, colour: Color) -> void:
	var h := size / 2.0
	var x := Vector3(h.x, 0, 0)
	var y := Vector3(0, h.y, 0)
	var z := Vector3(0, 0, h.z)
	quad(centre - x - y + z, centre + x - y + z, centre + x + y + z, centre - x + y + z, colour)  # front
	quad(centre + x - y - z, centre - x - y - z, centre - x + y - z, centre + x + y - z, colour)  # back
	quad(centre + x - y + z, centre + x - y - z, centre + x + y - z, centre + x + y + z, colour)  # right
	quad(centre - x - y - z, centre - x - y + z, centre - x + y + z, centre - x + y - z, colour)  # left
	quad(centre - x + y + z, centre + x + y + z, centre + x + y - z, centre - x + y - z, colour)  # top
	quad(centre - x - y - z, centre + x - y - z, centre + x - y + z, centre - x - y + z, colour)  # bottom


## An outline in x and y (anticlockwise seen from the front) pushed out from z = `back`
## to z = `front`. `bevel` cuts the edge between each flat face and the sides. `edge` is
## the sides' colour, when it is not the faces'.
func slab(outline: PackedVector2Array, back: float, front: float, colour: Color,
		bevel := 0.0, edge: Variant = null) -> void:
	var side: Color = colour if edge == null else edge
	var count := outline.size()
	var inner := outline if bevel <= 0.0 else _inset(outline, bevel)
	var cuts := Geometry2D.triangulate_polygon(inner)
	for k in range(0, cuts.size(), 3):
		var a := inner[cuts[k]]
		var b := inner[cuts[k + 1]]
		var c := inner[cuts[k + 2]]
		if (b - a).cross(c - a) < 0.0:  # make it anticlockwise
			var swap := b
			b = c
			c = swap
		tri(_at(a, front), _at(b, front), _at(c, front), colour)
		tri(_at(a, back), _at(c, back), _at(b, back), colour)
	for i in count:
		var j := (i + 1) % count
		quad(_at(outline[i], back + bevel), _at(outline[j], back + bevel),
			_at(outline[j], front - bevel), _at(outline[i], front - bevel), side)
		if bevel > 0.0:
			quad(_at(outline[i], front - bevel), _at(outline[j], front - bevel),
				_at(inner[j], front), _at(inner[i], front), side)
			quad(_at(outline[j], back + bevel), _at(outline[i], back + bevel),
				_at(inner[i], back), _at(inner[j], back), side)


## A flat ring facing +z (or -z with `facing` -1) at z, from `inside` to `outside`, in
## `sides` pieces. `colour` is one colour, or a Callable given each piece's angle.
func ring(inside: float, outside: float, z: float, sides: int, colour: Variant, facing := 1.0) -> void:
	for i in sides:
		var a := TAU * i / sides
		var b := TAU * (i + 1) / sides
		var shade: Color = colour.call((a + b) / 2.0) if colour is Callable else colour
		var a_in := Vector3(cos(a) * inside, sin(a) * inside, z)
		var a_out := Vector3(cos(a) * outside, sin(a) * outside, z)
		var b_in := Vector3(cos(b) * inside, sin(b) * inside, z)
		var b_out := Vector3(cos(b) * outside, sin(b) * outside, z)
		if facing > 0.0:
			quad(a_in, a_out, b_out, b_in, shade)
		else:
			quad(b_in, b_out, a_out, a_in, shade)


## The wall of a round hole or a round edge at `radius`, from z = `back` to `front`,
## facing outwards (or inwards with `facing` -1).
func wall(radius: float, back: float, front: float, sides: int, colour: Color, facing := 1.0) -> void:
	for i in sides:
		var a := TAU * i / sides
		var b := TAU * (i + 1) / sides
		var pa := Vector2(cos(a), sin(a)) * radius
		var pb := Vector2(cos(b), sin(b)) * radius
		if facing > 0.0:
			quad(_at(pa, back), _at(pb, back), _at(pb, front), _at(pa, front), colour)
		else:
			quad(_at(pb, back), _at(pa, back), _at(pa, front), _at(pb, front), colour)


func empty() -> bool:
	return _points.is_empty()


func mesh() -> ArrayMesh:
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = _points
	arrays[Mesh.ARRAY_NORMAL] = _normals
	arrays[Mesh.ARRAY_COLOR] = _colours
	arrays[Mesh.ARRAY_TEX_UV] = _uvs
	var made := ArrayMesh.new()
	made.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
	return made


## A corner of a rounded outline: the points of a quarter turn about `centre`, from
## `from` degrees, anticlockwise, in `steps` pieces.
static func arc(centre: Vector2, radius: float, from: float, steps: int) -> PackedVector2Array:
	var points := PackedVector2Array()
	for i in steps + 1:
		var angle := deg_to_rad(from + 90.0 * i / steps)
		points.append(centre + Vector2(cos(angle), sin(angle)) * radius)
	return points


static func _at(point: Vector2, z: float) -> Vector3:
	return Vector3(point.x, point.y, z)


## The outline moved inwards by `by`, corner for corner.
static func _inset(outline: PackedVector2Array, by: float) -> PackedVector2Array:
	var inner := PackedVector2Array()
	var count := outline.size()
	for i in count:
		var before := (outline[i] - outline[(i + count - 1) % count]).normalized()
		var after := (outline[(i + 1) % count] - outline[i]).normalized()
		var n1 := Vector2(-before.y, before.x)  # an anticlockwise outline's inside is to its left
		var n2 := Vector2(-after.y, after.x)
		inner.append(outline[i] + (n1 + n2) / maxf(1.0 + n1.dot(n2), 0.2) * by)
	return inner
