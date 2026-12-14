extends RefCounted
## The camera's picture, ready for a shader to draw.
##
## The tracker sends each frame as YUV 4:2:0: brightness for every pixel, then two
## colour planes of half the width and half the height. This keeps the three as
## textures and gives them to a shader, which turns them into colour as it draws. That
## is far cheaper on the Pi than making an RGB picture of every frame.
##
##     const Picture := preload("res://addons/console_motion/picture.gd")
##     var picture := Picture.new()
##
##     func _ready() -> void:
##         $Camera.material = picture.material       # a ColorRect the size of the picture
##
##     func _process(_delta: float) -> void:
##         var frame := tracker.take()
##         if frame != null:
##             picture.show(frame)
##
## Use the OpenGL renderer (`--rendering-driver opengl3_es`, `gl_compatibility`). A
## texture replaced thirty times a second took three quarters of a core and 1,900
## buffers on the Pi's Vulkan driver, and a quarter of a core and under 200 on OpenGL.
##
## The shader is picture.gdshader. Give _init another to change the look: it needs the
## same three `sampler2D` uniforms, brightness, blue_shift and red_shift.

const PLAIN := preload("res://addons/console_motion/picture.gdshader")
const PLANES: Array[StringName] = [&"brightness", &"blue_shift", &"red_shift"]

## Give this to the ColorRect or TextureRect that shows the picture.
var material := ShaderMaterial.new()
## The size of the picture last shown, or zero while there has been none.
var size := Vector2i.ZERO

var _textures: Array[ImageTexture] = []


func _init(shader: Shader = null) -> void:
	material.shader = shader if shader != null else PLAIN


## Shows a frame from the tracker. Returns false if it has no picture (--no-picture,
## or a puppet with no tracker), and leaves the last one up.
func show(frame: RefCounted) -> bool:
	return show_planes(frame.width, frame.height, frame.picture)


## Shows a picture given as YUV 4:2:0: `width` x `height` bytes of brightness, then the
## two colour planes at half the width and half the height.
func show_planes(width: int, height: int, planes: PackedByteArray) -> bool:
	var pixels := width * height
	@warning_ignore("integer_division")
	if pixels == 0 or planes.size() != pixels * 3 / 2:
		return false
	@warning_ignore("integer_division")
	var images: Array[Image] = [
		Image.create_from_data(width, height, false, Image.FORMAT_R8, planes.slice(0, pixels)),
		Image.create_from_data(width / 2, height / 2, false, Image.FORMAT_R8,
			planes.slice(pixels, pixels + pixels / 4)),
		Image.create_from_data(width / 2, height / 2, false, Image.FORMAT_R8,
			planes.slice(pixels + pixels / 4)),
	]
	if size == Vector2i(width, height):
		for i in 3:
			_textures[i].update(images[i])
		return true
	# The first picture, or one of a new size: new textures.
	size = Vector2i(width, height)
	_textures.clear()
	for i in 3:
		_textures.append(ImageTexture.create_from_image(images[i]))
		material.set_shader_parameter(PLANES[i], _textures[i])
	return true


## Shows a still where the camera's picture would be, at `width` x `height` (both
## even): for running a game with no camera. It goes through the same shader, so it
## looks as the camera's picture will.
func show_image(image: Image, width := 240, height := 180) -> void:
	var still: Image = image.duplicate()
	still.resize(width, height, Image.INTERPOLATE_BILINEAR)
	still.convert(Image.FORMAT_RGB8)
	var rgb := still.get_data()
	@warning_ignore("integer_division")
	var half_width := width / 2
	var bright := PackedByteArray()
	var blue := PackedByteArray()
	var red := PackedByteArray()
	bright.resize(width * height)
	@warning_ignore("integer_division")
	blue.resize(half_width * (height / 2))
	red.resize(blue.size())
	for y in height:
		for x in width:
			var at := (y * width + x) * 3
			var r := rgb[at]
			var g := rgb[at + 1]
			var b := rgb[at + 2]
			bright[y * width + x] = clampi(roundi(0.299 * r + 0.587 * g + 0.114 * b), 0, 255)
			if x % 2 == 0 and y % 2 == 0:
				@warning_ignore("integer_division")
				var half := (y / 2) * half_width + x / 2
				blue[half] = clampi(roundi(128.0 - 0.168736 * r - 0.331264 * g + 0.5 * b), 0, 255)
				red[half] = clampi(roundi(128.0 + 0.5 * r - 0.418688 * g - 0.081312 * b), 0, 255)
	bright.append_array(blue)
	bright.append_array(red)
	show_planes(width, height, bright)
