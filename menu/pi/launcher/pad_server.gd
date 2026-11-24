extends RefCounted
## The door the phones come in by (remote.gd): one small server, on one port. A
## phone's browser asks it for the remote's page and the files beside it; the page
## then opens a WebSocket to the same port, and talks over it. Each message, either
## way, is a JSON object whose "t" says what kind it is.
##
## A phone is known here by the number its socket was given, its pad. A pad that
## says nothing for a while is taken as gone; the page pings to stay.
##
## The WebSocket's handshake and frames (RFC 6455) are done here, not by the
## engine's WebSocketPeer: so the page and the socket share a port, and so a stray
## request to it (a browser's, a port scanner's) is answered or dropped quietly,
## where the engine would report an error for each.
##
## This is Wizard Siege's PadServer (game/net/pad_server.gd), with the files to
## serve handed in rather than loaded here. Keep the two alike.

## A pad's socket has opened, said something, or gone.
signal opened(pad: int)
signal received(pad: int, message: Dictionary)
signal closed(pad: int)

## Seconds a browser has to ask for a page and take it.
const REQUEST_TIMEOUT := 6.0
## Seconds of silence after which a pad is gone.
const QUIET := 6.0
## Seconds after its last words that a pad hung up on is told so, and the
## seconds it then has to take that in.
const CLOSE_AFTER := 0.2
const LINGER := 1.0
const MOST_PADS := 16
const MOST_REQUESTS := 32
## The longest request, and the longest message, read from a phone; and the
## most a phone may be behind in taking what it is sent.
const MOST_HEAD := 8192
const MOST_MESSAGE := 16384
const MOST_BEHIND := 1 << 20
const HANDSHAKE_KEY := "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"
enum { CONTINUATION = 0, TEXT = 1, BINARY = 2, CLOSE = 8, PING = 9, PONG = 10 }

var port := 0
## The path the page's WebSocket asks for. Each kind of page has its own, so that a
## page left open from something else on this port is turned away, not taken for a pad.
var socket_path := "/pad"
var _server := TCPServer.new()
## {peer, head, out, answered, age} for each browser being answered.
var _requests: Array[Dictionary] = []
## Pad → {peer, inbox, out, parts, quiet, leaving}: `leaving` is the seconds
## since the pad was hung up on, or -1.
var _pads := {}
var _next_pad := 1
## What is served: path → [type, bytes, kept].
var _files := {}


## Opens the door on that port. False if it cannot be had.
func open(wanted: int) -> bool:
	close()
	if _server.listen(wanted) != OK:
		return false
	port = wanted
	return true


## Gives the door a file to hand out: "/" is the page. `kept` lets a browser keep
## its copy for a day; the page itself is fetched fresh every time.
func serve(path: String, type: String, bytes: PackedByteArray, kept := false) -> void:
	_files[path] = [type, bytes, kept]


func close() -> void:
	for pad: int in _pads.keys():
		_pads[pad].peer.disconnect_from_host()
	for request in _requests:
		request.peer.disconnect_from_host()
	_pads.clear()
	_requests.clear()
	_server.stop()
	port = 0


func active() -> bool:
	return port != 0


## Sends a pad a message, at once: the menu may be about to close, and the phone
## should hear first.
func send(pad: int, message: Dictionary) -> void:
	if is_open(pad):
		_queue(_pads[pad], TEXT, JSON.stringify(message).to_utf8_buffer())
		_flush(_pads[pad])


## Hangs up on a pad, once what it has been sent has gone out. No word
## comes that it has closed.
func drop(pad: int) -> void:
	if is_open(pad):
		_pads[pad].leaving = 0.0


func is_open(pad: int) -> bool:
	return _pads.has(pad) and _pads[pad].leaving < 0.0


func poll(delta := 0.0) -> void:
	if not active():
		return
	_poll_requests(delta)
	_poll_pads(delta)


# --- The page -----------------------------------------------------------------

func _poll_requests(delta: float) -> void:
	while _server.is_connection_available():
		var peer := _server.take_connection()
		if _requests.size() >= MOST_REQUESTS:
			peer.disconnect_from_host()
			continue
		peer.set_no_delay(true)
		_requests.append({"peer": peer, "head": PackedByteArray(), "out": PackedByteArray(), "answered": false, "age": 0.0, "done": false, "pad": false})
	for request in _requests:
		request.age += delta
		var peer: StreamPeerTCP = request.peer
		peer.poll()
		if peer.get_status() != StreamPeerTCP.STATUS_CONNECTED or request.age > REQUEST_TIMEOUT:
			request.done = true
			continue
		if not request.answered:
			var waiting := peer.get_available_bytes()
			if waiting > 0:
				var got: Array = peer.get_partial_data(waiting)
				if got[0] == OK:
					request.head.append_array(got[1])
			var head: PackedByteArray = request.head
			var end := _head_end(head)
			if end >= 0:
				_answer(request, head.slice(0, end).get_string_from_ascii(), head.slice(end + 4))
			elif head.size() > MOST_HEAD:
				request.done = true
		if request.answered and not request.pad:
			var out: PackedByteArray = request.out
			if not out.is_empty():
				var sent: Array = peer.put_partial_data(out)
				if sent[0] != OK:
					request.done = true
					continue
				request.out = out.slice(int(sent[1]))
			if request.out.is_empty():
				request.done = true
	for request in _requests:
		if request.done and not request.pad:
			request.peer.disconnect_from_host()
	_requests = _requests.filter(func(r: Dictionary) -> bool: return not r.done)


## Where a request's head ends (its blank line), or -1 if it has not yet.
static func _head_end(head: PackedByteArray) -> int:
	for k in range(0, head.size() - 3):
		if head[k] == 13 and head[k + 1] == 10 and head[k + 2] == 13 and head[k + 3] == 10:
			return k
	return -1


## Answers a browser's request: the page, a file beside it, or no. A request
## for the socket makes the connection a pad, which takes over from here.
func _answer(request: Dictionary, head: String, rest: PackedByteArray) -> void:
	request.answered = true
	var lines := head.split("\r\n")
	var first := lines[0].split(" ")
	var path := first[1].get_slice("?", 0) if first.size() >= 2 else ""
	var headers := {}
	for k in range(1, lines.size()):
		var at := lines[k].find(":")
		if at > 0:
			headers[lines[k].substr(0, at).strip_edges().to_lower()] = lines[k].substr(at + 1).strip_edges()
	if first.size() >= 2 and first[0] == "GET" and path == socket_path and String(headers.get("upgrade", "")).to_lower() == "websocket" and headers.has("sec-websocket-key"):
		if _pads.size() >= MOST_PADS:
			request.out = _response("503 Service Unavailable", "text/plain; charset=utf-8", "Too many phones.".to_utf8_buffer(), false, true)
			return
		var hashing := HashingContext.new()
		hashing.start(HashingContext.HASH_SHA1)
		hashing.update((String(headers["sec-websocket-key"]) + HANDSHAKE_KEY).to_ascii_buffer())
		var accept := Marshalls.raw_to_base64(hashing.finish())
		var pad := _next_pad
		_next_pad += 1
		_pads[pad] = {
			"peer": request.peer, "inbox": rest, "parts": PackedByteArray(), "quiet": 0.0, "leaving": -1.0,
			"out": ("HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Accept: %s\r\n\r\n" % accept).to_ascii_buffer(),
		}
		request.pad = true
		request.done = true
		opened.emit(pad)
		return
	if path == "/index.html":
		path = "/"
	if first.size() < 2 or not first[0] in ["GET", "HEAD"] or not _files.has(path):
		request.out = _response("404 Not Found", "text/plain; charset=utf-8", "Nothing here.".to_utf8_buffer(), false, true)
		return
	var file: Array = _files[path]
	request.out = _response("200 OK", file[0], file[1], file[2], first[0] == "GET")


static func _response(status: String, type: String, body: PackedByteArray, kept: bool, with_body: bool) -> PackedByteArray:
	var head := "HTTP/1.1 %s\r\nContent-Type: %s\r\nContent-Length: %d\r\nCache-Control: %s\r\nConnection: close\r\n\r\n" % [
		status, type, body.size(), "max-age=86400" if kept else "no-store"]
	var out := head.to_ascii_buffer()
	if with_body:
		out.append_array(body)
	return out


# --- The pads -----------------------------------------------------------------

func _poll_pads(delta: float) -> void:
	for pad: int in _pads.keys():
		# A message may have had the pad closed.
		if not _pads.has(pad):
			continue
		var entry: Dictionary = _pads[pad]
		var peer: StreamPeerTCP = entry.peer
		peer.poll()
		var alive := peer.get_status() == StreamPeerTCP.STATUS_CONNECTED
		if alive and entry.leaving < 0.0:
			entry.quiet += delta
			var waiting := peer.get_available_bytes()
			if waiting > 0:
				var got: Array = peer.get_partial_data(waiting)
				if got[0] == OK:
					entry.inbox.append_array(got[1])
					entry.quiet = 0.0
			alive = _read_frames(pad, entry) and entry.quiet <= QUIET
		elif alive:
			# Hung up on: told so a moment after its last words, then let go.
			if entry.leaving < CLOSE_AFTER and entry.leaving + delta >= CLOSE_AFTER:
				_queue(entry, CLOSE, PackedByteArray([0x03, 0xE8]))
			entry.leaving += delta
			alive = entry.leaving < CLOSE_AFTER + LINGER
		if not _pads.has(pad):
			continue
		if alive:
			alive = _flush(entry)
		if not alive:
			peer.disconnect_from_host()
			var told: bool = entry.leaving < 0.0
			_pads.erase(pad)
			if told:
				closed.emit(pad)


## Sends what is waiting to go to a pad. False if the line is gone, or the
## phone has fallen too far behind.
func _flush(entry: Dictionary) -> bool:
	var out: PackedByteArray = entry.out
	if out.is_empty():
		return true
	var sent: Array = entry.peer.put_partial_data(out)
	if sent[0] != OK:
		return false
	entry.out = out.slice(int(sent[1]))
	return entry.out.size() <= MOST_BEHIND


## Adds a frame to what is waiting to go to a pad: one whole message.
func _queue(entry: Dictionary, kind: int, payload: PackedByteArray) -> void:
	var frame := PackedByteArray([0x80 | kind])
	var length := payload.size()
	if length < 126:
		frame.append(length)
	elif length < 65536:
		frame.append_array([126, length >> 8, length & 0xFF])
	else:
		frame.append(127)
		for shift in range(56, -8, -8):
			frame.append((length >> shift) & 0xFF)
	frame.append_array(payload)
	entry.out.append_array(frame)


## Takes the whole frames a pad has sent, each a message, a ping, or a
## goodbye. False if the pad has said goodbye or sent what no phone should.
func _read_frames(pad: int, entry: Dictionary) -> bool:
	var inbox: PackedByteArray = entry.inbox
	var at := 0
	while true:
		var left := inbox.size() - at
		if left < 2:
			break
		var first := inbox[at]
		var second := inbox[at + 1]
		var kind := first & 0x0F
		var length := second & 0x7F
		var head := 2
		# A phone's frames are always masked, and never use the reserved bits.
		if second & 0x80 == 0 or first & 0x70 != 0:
			return false
		if length == 126:
			if left < 4:
				break
			length = inbox[at + 2] << 8 | inbox[at + 3]
			head = 4
		elif length == 127:
			return false
		if length > MOST_MESSAGE:
			return false
		if left < head + 4 + length:
			break
		var payload := _unmask(inbox, at + head, length)
		at += head + 4 + length
		match kind:
			TEXT, CONTINUATION:
				if kind == TEXT:
					entry.parts = PackedByteArray()
				entry.parts.append_array(payload)
				if entry.parts.size() > MOST_MESSAGE:
					return false
				if first & 0x80 != 0:
					var message: Variant = JSON.parse_string(entry.parts.get_string_from_utf8())
					entry.parts = PackedByteArray()
					if message is Dictionary and message.get("t") is String:
						entry.inbox = inbox.slice(at)
						received.emit(pad, message)
						# The message may have had the pad hung up on, or closed.
						if not is_open(pad):
							return _pads.has(pad)
						inbox = entry.inbox
						at = 0
			PING:
				_queue(entry, PONG, payload)
			PONG, BINARY:
				pass
			CLOSE:
				_queue(entry, CLOSE, payload.slice(0, 2))
				_flush(entry)
				return false
			_:
				return false
	entry.inbox = inbox.slice(at) if at > 0 else inbox
	return true


## A frame's payload, unmasked: `length` bytes from four past `from`, where
## the mask's four bytes are.
static func _unmask(data: PackedByteArray, from: int, length: int) -> PackedByteArray:
	var out := data.slice(from + 4, from + 4 + length)
	# Eight bytes at a time, then what is left over.
	var wide := 0
	for k in 8:
		wide |= data[from + k % 4] << (k * 8)
	var whole := length - length % 8
	for k in range(0, whole, 8):
		out.encode_s64(k, out.decode_s64(k) ^ wide)
	for k in range(whole, length):
		out[k] = out[k] ^ data[from + k % 4]
	return out
