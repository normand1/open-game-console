// The camera's picture arrives as YUV: brightness at full size and two colour planes at
// half size. Three texture reads and a little arithmetic per pixel turn it into RGB.
//
// picture.gd fills the three textures. A game that wants its own look (big pixels, a
// tint) writes its own shader with these three uniforms and gives it to picture.gd.
shader_type canvas_item;

uniform sampler2D brightness : filter_linear;
uniform sampler2D blue_shift : filter_linear;
uniform sampler2D red_shift : filter_linear;
// 1 shows the picture as it is. Less darkens it, for what is drawn over it to stand out.
uniform float light = 1.0;

void fragment() {
	float y = texture(brightness, UV).r;
	float u = texture(blue_shift, UV).r - 0.5;
	float v = texture(red_shift, UV).r - 0.5;
	COLOR = vec4(light * vec3(y + 1.402 * v, y - 0.344 * u - 0.714 * v, y + 1.772 * u), 1.0);
}
