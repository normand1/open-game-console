export WINEDEBUG=err+all,+winediag
# The emulator draws its own interface (menu bar) through ANGLE -> Direct3D 11. On this Pi that
# froze the whole machine, so that DLL is switched off and the interface is drawn in software.
export WINEDLLOVERRIDES="$WINEDLLOVERRIDES;av_libglesv2=d"
# The Pi 4 GPU driver offers desktop OpenGL 3.1; Wine Direct3D 10/11 wants 3.2 or newer.
export MESA_GL_VERSION_OVERRIDE=3.3
export MESA_GLSL_VERSION_OVERRIDE=330
