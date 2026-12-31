package android.opengl;
/** As GLES20 here: counts calls, for tests/scene3d/RendererRun. A timer query answers at once: 1 ms. */
public final class GLES30 {
 public static final int GL_READ_FRAMEBUFFER = 100, GL_DRAW_FRAMEBUFFER = 101, GL_QUERY_RESULT = 102, GL_QUERY_RESULT_AVAILABLE = 103;
 private static boolean timing;
 public static void glBlitFramebuffer(Object... a) { GLES20.calls++; }
 public static void glInvalidateFramebuffer(Object... a) { GLES20.calls++; }
 public static void glRenderbufferStorageMultisample(Object... a) { GLES20.calls++; }
 public static void glGenQueries(int n, int[] q, int o) { GLES20.calls++; for (int i = 0; i < n; i++) q[o + i] = i + 1; }
 public static void glBeginQuery(int t, int q) { GLES20.calls++; if (timing) throw new IllegalStateException("a timer in a timer"); timing = true; }
 public static void glEndQuery(int t) { GLES20.calls++; if (!timing) throw new IllegalStateException("no timer running"); timing = false; }
 public static void glGetQueryObjectuiv(int q, int w, int[] v, int o) { GLES20.calls++; v[o] = w == GL_QUERY_RESULT ? 1000000 : 1; }
}
