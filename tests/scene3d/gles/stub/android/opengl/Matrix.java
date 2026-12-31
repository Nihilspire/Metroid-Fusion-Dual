package android.opengl;
/** Android's own sums (column by column), for pictures on the desktop. */
public final class Matrix {
  public static void setIdentityM(float[] m, int o) { for (int i = 0; i < 16; i++) m[o + i] = i % 5 == 0 ? 1 : 0; }
  public static void multiplyMM(float[] r, int ro, float[] a, int ao, float[] b, int bo) {
    float[] t = new float[16];
    for (int c = 0; c < 4; c++) for (int w = 0; w < 4; w++) { float s = 0; for (int k = 0; k < 4; k++) s += a[ao + k * 4 + w] * b[bo + c * 4 + k]; t[c * 4 + w] = s; }
    System.arraycopy(t, 0, r, ro, 16);
  }
  public static void perspectiveM(float[] m, int o, float fovy, float asp, float n, float f) {
    float g = 1f / (float) Math.tan(fovy * (Math.PI / 360.0)), d = 1f / (n - f);
    for (int i = 0; i < 16; i++) m[o + i] = 0;
    m[o] = g / asp; m[o + 5] = g; m[o + 10] = (f + n) * d; m[o + 11] = -1; m[o + 14] = 2 * f * n * d;
  }
  public static void orthoM(float[] m, int o, float l, float r, float b, float t, float n, float f) {
    for (int i = 0; i < 16; i++) m[o + i] = 0;
    m[o] = 2 / (r - l); m[o + 5] = 2 / (t - b); m[o + 10] = -2 / (f - n); m[o + 12] = -(r + l) / (r - l); m[o + 13] = -(t + b) / (t - b); m[o + 14] = -(f + n) / (f - n); m[o + 15] = 1;
  }
  public static void setLookAtM(float[] m, int o, float ex, float ey, float ez, float cx, float cy, float cz, float ux, float uy, float uz) {
    float fx = cx - ex, fy = cy - ey, fz = cz - ez, q = 1f / (float) Math.sqrt(fx * fx + fy * fy + fz * fz); fx *= q; fy *= q; fz *= q;
    float sx = fy * uz - fz * uy, sy = fz * ux - fx * uz, sz = fx * uy - fy * ux; q = 1f / (float) Math.sqrt(sx * sx + sy * sy + sz * sz); sx *= q; sy *= q; sz *= q;
    float vx = sy * fz - sz * fy, vy = sz * fx - sx * fz, vz = sx * fy - sy * fx;
    float[] r = { sx, vx, -fx, 0, sy, vy, -fy, 0, sz, vz, -fz, 0, 0, 0, 0, 1 }; System.arraycopy(r, 0, m, o, 16);
    for (int i = 0; i < 4; i++) m[o + 12 + i] += m[o + i] * -ex + m[o + 4 + i] * -ey + m[o + 8 + i] * -ez;
  }
}
