extends RefCounted
## A QR code for a short piece of text, so the TV can show a phone's camera the
## address to open. Bytes only, in the six smallest sizes (up to 134 bytes), which
## need no version marks. A code is made at the stronger error correction, M, when
## that costs it no extra size, else at L.
##
## Pure data: no scene, rendering, or platform dependencies but `image()`.
## This is Wizard Siege's QrCode (game/net/qr_code.gd) as it stands there.

## Per version (1 to 6), for L then M: [check codewords a block, blocks,
## data codewords a block].
const BLOCKS := [
	[[7, 1, 19], [10, 1, 16]],
	[[10, 1, 34], [16, 1, 28]],
	[[15, 1, 55], [26, 1, 44]],
	[[20, 1, 80], [18, 2, 32]],
	[[26, 1, 108], [24, 2, 43]],
	[[18, 2, 68], [16, 4, 27]],
]
## The format's two bits for L and M.
const LEVEL_BITS := [1, 0]
const MASKS := 8


## The most bytes a code of that version and level (0 for L, 1 for M) holds.
static func capacity(version: int, level: int) -> int:
	var plan: Array = BLOCKS[version - 1][level]
	# The mode, the count and the terminator take two bytes between them.
	return int(plan[1]) * int(plan[2]) - 2


## The code's modules, a row to each array, 1 for dark: empty if the text is
## too long for the sizes made here.
static func modules(text: String) -> Array[PackedByteArray]:
	var data := text.to_utf8_buffer()
	var version := 0
	var level := 0
	for v in range(1, BLOCKS.size() + 1):
		if data.size() <= capacity(v, 0):
			version = v
			level = 1 if data.size() <= capacity(v, 1) else 0
			break
	if version == 0:
		return []
	var plan: Array = BLOCKS[version - 1][level]
	var stream := _with_checks(_codewords(data, int(plan[1]) * int(plan[2])), int(plan[0]), int(plan[1]), int(plan[2]))
	var size := 17 + version * 4
	var blank: Array[PackedByteArray] = []
	var fixed: Array[PackedByteArray] = []
	for y in size:
		var row := PackedByteArray()
		row.resize(size)
		blank.append(row)
		fixed.append(row.duplicate())
	_draw_fixed(blank, fixed, version)
	_place(blank, fixed, stream)
	var best: Array[PackedByteArray] = []
	var least := -1
	for mask in MASKS:
		var grid: Array[PackedByteArray] = []
		for row in blank:
			grid.append(row.duplicate())
		_mask(grid, fixed, mask)
		_draw_format(grid, fixed, level, mask)
		var penalty := _penalty(grid)
		if least < 0 or penalty < least:
			least = penalty
			best = grid
	return best


## The code as a picture, dark on white, each module `scale` pixels across
## inside a quiet border `quiet` modules wide. Null if the text is too long.
static func image(text: String, scale := 1, quiet := 4) -> Image:
	var grid := modules(text)
	if grid.is_empty():
		return null
	var side := (grid.size() + quiet * 2) * scale
	var out := Image.create(side, side, false, Image.FORMAT_L8)
	out.fill(Color.WHITE)
	for y in grid.size():
		for x in grid.size():
			if grid[y][x] == 1:
				out.fill_rect(Rect2i((x + quiet) * scale, (y + quiet) * scale, scale, scale), Color.BLACK)
	return out


# --- The data ------------------------------------------------------------

## The text as data codewords: its mode, its length, its bytes, and padding.
static func _codewords(data: PackedByteArray, count: int) -> PackedByteArray:
	var bits := PackedByteArray()
	_push(bits, 4, 4)
	_push(bits, data.size(), 8)
	for byte in data:
		_push(bits, byte, 8)
	for k in mini(4, count * 8 - bits.size()):
		bits.append(0)
	while bits.size() % 8 != 0:
		bits.append(0)
	var out := PackedByteArray()
	for k in range(0, bits.size(), 8):
		var byte := 0
		for j in 8:
			byte = byte << 1 | bits[k + j]
		out.append(byte)
	var pad := 0xEC
	while out.size() < count:
		out.append(pad)
		pad = 0x11 if pad == 0xEC else 0xEC
	return out


static func _push(bits: PackedByteArray, value: int, length: int) -> void:
	for k in range(length - 1, -1, -1):
		bits.append((value >> k) & 1)


## The data cut into blocks, each with its Reed-Solomon check codewords, and
## the blocks interleaved as the code is read.
static func _with_checks(data: PackedByteArray, checks: int, blocks: int, each: int) -> PackedByteArray:
	var divisor := _divisor(checks)
	var parts: Array[PackedByteArray] = []
	var tails: Array[PackedByteArray] = []
	for k in blocks:
		var part := data.slice(k * each, (k + 1) * each)
		parts.append(part)
		tails.append(_remainder(part, divisor))
	var out := PackedByteArray()
	for i in each:
		for part in parts:
			out.append(part[i])
	for i in checks:
		for tail in tails:
			out.append(tail[i])
	return out


static func _multiply(x: int, y: int) -> int:
	var z := 0
	for k in range(7, -1, -1):
		z = (z << 1) ^ ((z >> 7) * 0x11D)
		z ^= ((y >> k) & 1) * x
	return z


static func _divisor(degree: int) -> PackedByteArray:
	var out := PackedByteArray()
	out.resize(degree)
	out[degree - 1] = 1
	var root := 1
	for i in degree:
		for j in degree:
			out[j] = _multiply(out[j], root)
			if j + 1 < degree:
				out[j] = out[j] ^ out[j + 1]
		root = _multiply(root, 2)
	return out


static func _remainder(data: PackedByteArray, divisor: PackedByteArray) -> PackedByteArray:
	var out := PackedByteArray()
	out.resize(divisor.size())
	for byte in data:
		var factor := byte ^ out[0]
		out.remove_at(0)
		out.append(0)
		for k in divisor.size():
			out[k] = out[k] ^ _multiply(divisor[k], factor)
	return out


# --- The modules -----------------------------------------------------------

static func _put(grid: Array[PackedByteArray], fixed: Array[PackedByteArray], x: int, y: int, dark: bool) -> void:
	grid[y][x] = 1 if dark else 0
	fixed[y][x] = 1


## The parts every code of this version has: the timing lines, the three
## finders, the alignment mark, and room for the format.
static func _draw_fixed(grid: Array[PackedByteArray], fixed: Array[PackedByteArray], version: int) -> void:
	var size := grid.size()
	for k in size:
		_put(grid, fixed, 6, k, k % 2 == 0)
		_put(grid, fixed, k, 6, k % 2 == 0)
	for center: Vector2i in [Vector2i(3, 3), Vector2i(size - 4, 3), Vector2i(3, size - 4)]:
		for dy in range(-4, 5):
			for dx in range(-4, 5):
				var x := center.x + dx
				var y := center.y + dy
				if x >= 0 and y >= 0 and x < size and y < size:
					var ring := maxi(absi(dx), absi(dy))
					_put(grid, fixed, x, y, ring != 2 and ring != 4)
	if version >= 2:
		for dy in range(-2, 3):
			for dx in range(-2, 3):
				_put(grid, fixed, size - 7 + dx, size - 7 + dy, maxi(absi(dx), absi(dy)) != 1)
	_draw_format(grid, fixed, 0, 0)


## The format, twice over: the level and the mask, with their own check bits.
static func _draw_format(grid: Array[PackedByteArray], fixed: Array[PackedByteArray], level: int, mask: int) -> void:
	var size := grid.size()
	var data: int = int(LEVEL_BITS[level]) << 3 | mask
	var rest := data
	for k in 10:
		rest = (rest << 1) ^ ((rest >> 9) * 0x537)
	var bits := (data << 10 | rest) ^ 0x5412
	for k in 6:
		_put(grid, fixed, 8, k, (bits >> k) & 1 == 1)
	_put(grid, fixed, 8, 7, (bits >> 6) & 1 == 1)
	_put(grid, fixed, 8, 8, (bits >> 7) & 1 == 1)
	_put(grid, fixed, 7, 8, (bits >> 8) & 1 == 1)
	for k in range(9, 15):
		_put(grid, fixed, 14 - k, 8, (bits >> k) & 1 == 1)
	for k in 8:
		_put(grid, fixed, size - 1 - k, 8, (bits >> k) & 1 == 1)
	for k in range(8, 15):
		_put(grid, fixed, 8, size - 15 + k, (bits >> k) & 1 == 1)
	_put(grid, fixed, 8, size - 8, true)


## The codewords laid in, two columns at a time from the right, up then down.
static func _place(grid: Array[PackedByteArray], fixed: Array[PackedByteArray], stream: PackedByteArray) -> void:
	var size := grid.size()
	var k := 0
	var right := size - 1
	while right >= 1:
		if right == 6:
			right = 5
		for step in size:
			for j in 2:
				var x := right - j
				var upward := ((right + 1) & 2) == 0
				var y := size - 1 - step if upward else step
				if fixed[y][x] == 0 and k < stream.size() * 8:
					grid[y][x] = (stream[k >> 3] >> (7 - (k & 7))) & 1
					k += 1
		right -= 2


static func _mask(grid: Array[PackedByteArray], fixed: Array[PackedByteArray], mask: int) -> void:
	var size := grid.size()
	for y in size:
		for x in size:
			if fixed[y][x] == 1:
				continue
			var flip := false
			match mask:
				0:
					flip = (x + y) % 2 == 0
				1:
					flip = y % 2 == 0
				2:
					flip = x % 3 == 0
				3:
					flip = (x + y) % 3 == 0
				4:
					flip = (x / 3 + y / 2) % 2 == 0
				5:
					flip = x * y % 2 + x * y % 3 == 0
				6:
					flip = (x * y % 2 + x * y % 3) % 2 == 0
				7:
					flip = ((x + y) % 2 + x * y % 3) % 2 == 0
			if flip:
				grid[y][x] = 1 - grid[y][x]


## How hard a masked code is to read, by the standard's four rules: long
## runs, blocks of one colour, shapes like a finder, and too much dark or light.
static func _penalty(grid: Array[PackedByteArray]) -> int:
	var size := grid.size()
	var out := 0
	var dark := 0
	for across in 2:
		for a in size:
			var line := PackedByteArray()
			for b in size:
				line.append(grid[a][b] if across == 0 else grid[b][a])
			var run := 1
			for b in range(1, size):
				if line[b] == line[b - 1]:
					run += 1
					if run == 5:
						out += 3
					elif run > 5:
						out += 1
				else:
					run = 1
			for b in size - 10:
				if _finder_like(line, b):
					out += 40
	for y in size:
		for x in size:
			dark += grid[y][x]
			if x + 1 < size and y + 1 < size and grid[y][x] == grid[y][x + 1] and grid[y][x] == grid[y + 1][x] and grid[y][x] == grid[y + 1][x + 1]:
				out += 3
	var total := size * size
	out += (ceili(absf(dark * 20.0 - total * 10.0) / total) - 1) * 10
	return out


## Whether the eleven modules from `at` are a finder's stripes with light on a side.
static func _finder_like(line: PackedByteArray, at: int) -> bool:
	const AHEAD := [1, 0, 1, 1, 1, 0, 1, 0, 0, 0, 0]
	var ahead := true
	var behind := true
	for k in 11:
		if line[at + k] != AHEAD[k]:
			ahead = false
		if line[at + k] != AHEAD[10 - k]:
			behind = false
	return ahead or behind
