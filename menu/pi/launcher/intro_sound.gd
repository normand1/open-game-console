extends Node
## The intro's sounds. launcher.gd gives it every cue ([seconds into the intro, sound,
## loudness in dB, pitch]) and then the intro's clock each frame, and it plays each cue
## as the clock passes it. So the sounds keep time with the pictures even when the clock
## waits for a picture to load.
##
## The sounds are the WAV files in sounds/, made by art/make_sounds.py. They are read
## straight from the folder as the menu starts, since a project run with `godot --path`
## has no imported copies of them.

const VOICES := 10

var _sounds := {}
var _voices: Array[AudioStreamPlayer] = []
var _next := 0
var _cues: Array = []
var _played := 0


func _ready() -> void:
	var folder := ProjectSettings.globalize_path("res://sounds/")
	for file in DirAccess.get_files_at(folder):
		if file.ends_with(".wav"):
			var sound := _read_wav(folder.path_join(file))
			if sound != null:
				_sounds[file.get_basename()] = sound
	for i in VOICES:
		var voice := AudioStreamPlayer.new()
		add_child(voice)
		_voices.append(voice)


func set_cues(cues: Array) -> void:
	_cues = cues.duplicate()
	_cues.sort_custom(func(a: Array, b: Array) -> bool: return a[0] < b[0])
	_played = 0


## Plays every cue the clock has now passed.
func play_to(t: float) -> void:
	while _played < _cues.size() and _cues[_played][0] < t:
		var cue: Array = _cues[_played]
		_played += 1
		if t - cue[0] < 0.2:  # one a slow frame held back still plays; a pile of them doesn't
			_play(cue[1], cue[2], cue[3])


## The intro was skipped: what is playing dies away quickly, and nothing more starts.
## Plays one sound now, outside the intro: the menu's blips (launcher.gd).
func play(sound: String, loudness := -8.0) -> void:
	_play(sound, loudness, 1.0)


func hush() -> void:
	_cues.clear()
	_played = 0
	for voice in _voices:
		if voice.playing:
			var tween := voice.create_tween()
			tween.tween_property(voice, "volume_db", -60.0, 0.15)
			tween.tween_callback(voice.stop)


func _play(sound: String, loudness: float, pitch: float) -> void:
	if not _sounds.has(sound):
		return
	# A voice that has finished, if there is one, so a long sound (the chime) is not cut
	# off by short ones; otherwise the one that has played longest.
	var voice := _voices[_next]
	for i in VOICES:
		var free := _voices[(_next + i) % VOICES]
		if not free.playing:
			voice = free
			break
	_next = (_voices.find(voice) + 1) % VOICES
	voice.stream = _sounds[sound]
	voice.volume_db = loudness
	voice.pitch_scale = pitch
	voice.play()


## A WAV file of 16-bit samples on one channel, which is all make_sounds.py writes.
func _read_wav(path: String) -> AudioStreamWAV:
	var bytes := FileAccess.get_file_as_bytes(path)
	if bytes.size() < 44 or bytes.slice(0, 4).get_string_from_ascii() != "RIFF":
		return null
	var sound := AudioStreamWAV.new()
	sound.format = AudioStreamWAV.FORMAT_16_BITS
	var at := 12
	while at + 8 <= bytes.size():  # a WAV is a list of named chunks
		var chunk := bytes.slice(at, at + 4).get_string_from_ascii()
		var size := bytes.decode_u32(at + 4)
		if chunk == "fmt ":
			sound.stereo = bytes.decode_u16(at + 10) == 2
			sound.mix_rate = bytes.decode_u32(at + 12)
		elif chunk == "data":
			sound.data = bytes.slice(at + 8, at + 8 + size)
			return sound
		at += 8 + size + size % 2
	return null
