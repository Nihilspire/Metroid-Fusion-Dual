package android.opengl;
/** As GLES20 here, for tests/scene3d/RendererRun. */
public final class GLES31 {
 public static void glGetMultisamplefv(int w, int i, float[] v, int o) { GLES20.calls++; v[o] = v[o + 1] = 0.5f; }
}
