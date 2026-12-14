/* sdl-es-first: makes an SDL2 program ask for OpenGL ES before it makes its window.
 *
 * On a console whose graphics driver has OpenGL ES through EGL and nothing else (an
 * Orange Pi 4 Pro: Imagination's driver has no desktop OpenGL, and none through GLX),
 * SDL chooses between the driver and Mesa's software OpenGL as the window is made, by
 * the profile asked for by then. A program that makes its window first and asks for
 * OpenGL ES after, as gmloadernext does, is drawn by the processor. Loaded before
 * such a program (LD_PRELOAD), this asks for OpenGL ES 2 as the window is made, and
 * the program's own request, made after, still stands for its context.
 *
 * Only for a program known to draw with OpenGL ES: one that wants desktop OpenGL gets
 * no context at all with this.
 *
 * make-image.sh builds it into the image, and ./game-env names it to the console
 * (CONSOLE_ES_FIRST), which starts GameMaker's loader with it (the store's
 * entries.for_the_console). By hand:
 *
 *   gcc -shared -fPIC -O2 -o sdl-es-first.so sdl-es-first.c -ldl
 *   LD_PRELOAD=/path/sdl-es-first.so SDL_OPENGL_ES_DRIVER=1 ./the-game
 */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <stdint.h>

#define SDL_WINDOW_OPENGL 0x00000002u
#define SDL_GL_CONTEXT_MAJOR_VERSION 17
#define SDL_GL_CONTEXT_MINOR_VERSION 18
#define SDL_GL_CONTEXT_PROFILE_MASK 21
#define SDL_GL_CONTEXT_PROFILE_ES 0x0004

/* Weak: a port's launch script is a shell, and its other programs have no SDL. */
extern int SDL_GL_SetAttribute(int attribute, int value) __attribute__((weak));
extern int SDL_GL_GetAttribute(int attribute, int *value) __attribute__((weak));

typedef void *(*create_window)(const char *, int, int, int, int, uint32_t);

void *SDL_CreateWindow(const char *title, int x, int y, int w, int h, uint32_t flags)
{
	create_window real = (create_window)dlsym(RTLD_NEXT, "SDL_CreateWindow");
	int profile = 0;

	if (!real)
		return 0;
	if ((flags & SDL_WINDOW_OPENGL) && SDL_GL_SetAttribute && SDL_GL_GetAttribute) {
		SDL_GL_GetAttribute(SDL_GL_CONTEXT_PROFILE_MASK, &profile);
		if (profile != SDL_GL_CONTEXT_PROFILE_ES) {
			SDL_GL_SetAttribute(SDL_GL_CONTEXT_PROFILE_MASK, SDL_GL_CONTEXT_PROFILE_ES);
			SDL_GL_SetAttribute(SDL_GL_CONTEXT_MAJOR_VERSION, 2);
			SDL_GL_SetAttribute(SDL_GL_CONTEXT_MINOR_VERSION, 0);
		}
	}
	return real(title, x, y, w, h, flags);
}
