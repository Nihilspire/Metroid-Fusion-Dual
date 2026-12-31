package android.util;
/** Enough for tests/scene3d/RendererRun: Renderer3D logs its depth buffer once. */
public final class Log {
    public static int i(String tag, String msg) { System.out.println(tag + ": " + msg); return 0; }
 public static int e(String t, String m) { System.out.println("E " + t + ": " + m); return 0; }
}
