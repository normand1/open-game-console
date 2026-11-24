// One string, drawn in a rectangle that lies along it: `pad` pixels beyond each end and
// room either side for it to swing.
//
// A string pulled aside at one point is two straight lines meeting at the finger. Let
// go, it does not wobble as a curve: the corner splits in two, and the two run along
// the string in opposite ways, turning over at each end. shape() is the string as it
// was let go, repeated upside down beyond each end, and the string at any moment is
// half of that slid one way plus half slid the other. `phase` counts the swings since
// it was let go, played far slower than the real thing so the corners can be seen.
shader_type canvas_item;

uniform vec2 size = vec2(100.0, 24.0);  // of the rectangle, in pixels
uniform float span = 76.0;  // the string's length
uniform float pad = 12.0;
uniform float pull = 0.0;  // how far aside the string is, at most, in pixels
uniform float plucked = 0.5;  // where along it, 0 to 1
uniform float phase = 0.0;
uniform float ghosts = 0.0;  // 1 while it rings: two fainter strings at other moments of the swing
uniform float lit = 0.0;  // 1 as it is plucked, falling to 0
uniform float fade = 1.0;
uniform vec4 colour : source_color = vec4(1.0);

float shape(float s) {
	s = mod(s, 2.0);
	float way = 1.0;
	if (s > 1.0) {
		s = 2.0 - s;
		way = -1.0;
	}
	return way * (s < plucked ? s / plucked : (1.0 - s) / (1.0 - plucked));
}

// How far the pixel at `p` is from the string as it is `t` into its swing.
float away(vec2 p, float u, float beyond, float t) {
	float aside = pull * 0.5 * (shape(u - t) + shape(u + t));
	return length(vec2(p.y - aside, beyond));
}

void fragment() {
	vec2 p = UV * size - vec2(pad, 0.5 * size.y);
	float u = clamp(p.x / span, 0.0, 1.0);
	float beyond = max(max(-p.x, p.x - span), 0.0);
	float t = 2.0 * phase;

	float far = away(p, u, beyond, t);
	float core = smoothstep(1.8, 0.6, far);
	float glow = exp(-0.32 * far);
	float faint = 0.0;
	if (ghosts > 0.0) {
		float first = away(p, u, beyond, t + 0.62);
		float second = away(p, u, beyond, t + 1.27);
		faint = ghosts * (0.5 * (smoothstep(1.8, 0.6, first) + smoothstep(1.8, 0.6, second))
			+ 0.22 * (exp(-0.32 * first) + exp(-0.32 * second)));
	}
	vec3 shade = mix(colour.rgb, vec3(1.0), clamp(core * (0.45 + 0.55 * lit), 0.0, 1.0));
	COLOR = vec4(shade, clamp(core + (0.5 + 0.5 * lit) * glow + faint, 0.0, 1.0) * fade);
}
