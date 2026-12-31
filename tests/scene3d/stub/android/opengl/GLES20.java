package android.opengl;
/** Counts calls: enough for tests/scene3d/RendererRun. Generated from what Renderer3D uses, and Fx3D and GlTime (0.23): a driver that says GLES 3.2 and takes every shader. */
public final class GLES20 {
 public static long calls; public static int peakBuffer, liveBuffers, peakBuffers; private static int next = 1;
 /** Textures, framebuffers, renderbuffers and shaders made and not deleted; a new context has none. */
 public static int liveTextures, liveFrames, liveRenders, liveShaders;
 public static void newContext() { liveBuffers = liveTextures = liveFrames = liveRenders = liveShaders = 0; }
 public static final int GL_ARRAY_BUFFER = 1;
 public static final int GL_BLEND = 2;
 public static final int GL_CLAMP_TO_EDGE = 3;
 public static final int GL_COLOR_BUFFER_BIT = 4;
 public static final int GL_CULL_FACE = 5;
 public static final int GL_DEPTH_BUFFER_BIT = 6;
 public static final int GL_DEPTH_TEST = 7;
 public static final int GL_FLOAT = 8;
 public static final int GL_FRAGMENT_SHADER = 9;
 public static final int GL_LEQUAL = 10;
 public static final int GL_LESS = 11;
 public static final int GL_LUMINANCE = 12;
 public static final int GL_NEAREST = 13;
 public static final int GL_ONE = 14, GL_ZERO = 0;
 public static final int GL_REPEAT = 15;
 public static final int GL_RGB = 16;
 public static final int GL_RGBA = 17;
 public static final int GL_SRC_ALPHA = 18;
 public static final int GL_STATIC_DRAW = 19;
 public static final int GL_STREAM_DRAW = 20;
 public static final int GL_TEXTURE0 = 21;
 public static final int GL_TEXTURE1 = 22;
 public static final int GL_TEXTURE2 = 23;
 public static final int GL_TEXTURE_2D = 24;
 public static final int GL_TEXTURE_MAG_FILTER = 25;
 public static final int GL_TEXTURE_MIN_FILTER = 26;
 public static final int GL_TEXTURE_WRAP_S = 27;
 public static final int GL_TEXTURE_WRAP_T = 28;
 public static final int GL_TRIANGLES = 29;
 public static final int GL_UNPACK_ALIGNMENT = 30;
 public static final int GL_UNSIGNED_BYTE = 31;
 public static final int GL_UNSIGNED_SHORT_5_6_5 = 32;
 public static final int GL_VERTEX_SHADER = 33;
 public static final int GL_ALWAYS = 34;
 public static final int GL_POLYGON_OFFSET_FILL = 35;
 public static final int GL_DEPTH_BITS = 36;
 public static final int GL_RENDERER = 37;
 public static final int GL_COLOR_ATTACHMENT0 = 42;
 public static final int GL_COMPILE_STATUS = 43;
 public static final int GL_CONSTANT_ALPHA = 44;
 public static final int GL_DEPTH_ATTACHMENT = 45;
 public static final int GL_DEPTH_COMPONENT16 = 46;
 public static final int GL_EXTENSIONS = 47;
 public static final int GL_FRAMEBUFFER = 48;
 public static final int GL_FRAMEBUFFER_COMPLETE = 49;
 public static final int GL_LINEAR = 50;
 public static final int GL_LINK_STATUS = 51;
 public static final int GL_POINTS = 52;
 public static final int GL_RENDERBUFFER = 53;
 public static final int GL_VERSION = 54;
 public static void glPolygonOffset(Object... a) { calls++; }
 public static void glGetIntegerv(int p, int[] v, int o) { calls++; v[o] = 24; }
 public static String glGetString(int p) { calls++; return p == GL_VERSION ? "OpenGL ES 3.2 stub" : p == GL_EXTENSIONS ? "GL_OES_sample_variables GL_EXT_disjoint_timer_query" : "stub"; }
 public static void glActiveTexture(Object... a) { calls++; }
 public static void glAttachShader(Object... a) { calls++; }
 public static void glBindBuffer(Object... a) { calls++; }
 public static void glBindTexture(Object... a) { calls++; }
 public static void glBlendFunc(Object... a) { calls++; }
 public static void glBlendFuncSeparate(Object... a) { calls++; }
 public static void glClear(Object... a) { calls++; }
 public static void glClearColor(Object... a) { calls++; }
 public static void glCompileShader(Object... a) { calls++; }
 public static void glDepthFunc(Object... a) { calls++; }
 public static void glDepthMask(Object... a) { calls++; }
 public static void glDisable(Object... a) { calls++; }
 public static void glDrawArrays(Object... a) { calls++; }
 public static void glEnable(Object... a) { calls++; }
 public static void glEnableVertexAttribArray(Object... a) { calls++; }
 public static void glLinkProgram(Object... a) { calls++; }
 public static void glPixelStorei(Object... a) { calls++; }
 public static void glShaderSource(Object... a) { calls++; }
 public static void glTexParameteri(Object... a) { calls++; }
 public static void glUniform1i(Object... a) { calls++; }
 public static void glUniform1f(Object... a) { calls++; }
 public static void glUniform2f(Object... a) { calls++; }
 public static void glUniform3f(Object... a) { calls++; }
 public static void glUniform4f(Object... a) { calls++; }
 public static void glUniformMatrix4fv(Object... a) { calls++; }
 public static void glUseProgram(Object... a) { calls++; }
 public static void glVertexAttribPointer(Object... a) { calls++; }
 public static void glViewport(Object... a) { calls++; }
 public static void glGenTextures(int n, int[] t, int o) { calls++; liveTextures += n; for (int i = 0; i < n; i++) t[o + i] = next++; }
 public static void glGenBuffers(int n, int[] t, int o) { calls++; for (int i = 0; i < n; i++) t[o + i] = next++; liveBuffers += n; if (liveBuffers > peakBuffers) peakBuffers = liveBuffers; }
 public static void glDeleteBuffers(int n, int[] t, int o) { calls++; liveBuffers -= n; }
 public static int glCreateProgram() { calls++; return next++; }
 public static int glCreateShader(int t) { calls++; liveShaders++; return next++; }
 public static int glGetAttribLocation(int p, String s) { calls++; return 1; }
 public static int glGetUniformLocation(int p, String s) { calls++; return 1; }
 public static void glBufferData(int t, int n, java.nio.Buffer d, int u) { calls++; if (n < 0 || d.remaining() * 4 < n) throw new IllegalArgumentException("buffer too small " + n + " " + d.remaining()); if (n > peakBuffer) peakBuffer = n; }
 public static void glTexImage2D(int t, int l, int f, int w, int h, int b, int fm, int ty, java.nio.Buffer d) { calls++; }
 public static void glTexSubImage2D(int t, int l, int x, int y, int w, int h, int f, int ty, java.nio.Buffer d) { calls++; int bpp = f == GL_RGBA ? 4 : f == GL_LUMINANCE ? 1 : 2; if (d.remaining() < w * h * bpp) throw new IllegalArgumentException("short upload " + w + "x" + h + " " + d.remaining()); if (x < 0 || y < 0 || y + h > 1024) throw new IllegalArgumentException("outside " + y + " " + h); }
 public static void glBindAttribLocation(Object... a) { calls++; }
 public static void glBindFramebuffer(Object... a) { calls++; }
 public static void glBindRenderbuffer(Object... a) { calls++; }
 public static void glBlendColor(Object... a) { calls++; }
 public static void glColorMask(Object... a) { calls++; }
 public static void glCopyTexSubImage2D(Object... a) { calls++; }
 public static void glDisableVertexAttribArray(Object... a) { calls++; }
 public static void glFramebufferRenderbuffer(Object... a) { calls++; }
 public static void glFramebufferTexture2D(Object... a) { calls++; }
 public static void glRenderbufferStorage(Object... a) { calls++; }
 public static void glGenFramebuffers(int n, int[] t, int o) { calls++; liveFrames += n; for (int i = 0; i < n; i++) t[o + i] = next++; }
 public static void glGenRenderbuffers(int n, int[] t, int o) { calls++; liveRenders += n; for (int i = 0; i < n; i++) t[o + i] = next++; }
 public static void glDeleteFramebuffers(int n, int[] t, int o) { calls++; for (int i = 0; i < n; i++) if (t[o + i] != 0) liveFrames--; }
 public static void glDeleteRenderbuffers(int n, int[] t, int o) { calls++; for (int i = 0; i < n; i++) if (t[o + i] != 0) liveRenders--; }
 public static void glDeleteTextures(int n, int[] t, int o) { calls++; for (int i = 0; i < n; i++) if (t[o + i] != 0) liveTextures--; }
 public static void glDeleteShader(int s) { calls++; liveShaders--; }
 public static int glCheckFramebufferStatus(int t) { calls++; return GL_FRAMEBUFFER_COMPLETE; }
 public static void glGetProgramiv(int p, int w, int[] v, int o) { calls++; v[o] = 1; }
 public static String glGetProgramInfoLog(int p) { calls++; return ""; }
 public static void glGetShaderiv(int p, int w, int[] v, int o) { calls++; v[o] = 1; }
 public static String glGetShaderInfoLog(int p) { calls++; return ""; }
}
