package com.jack.fusiondual;

import android.opengl.GLES20;
import android.opengl.GLES30;

/**
 * How long a 3D frame takes, for SHOW FPS (0.23): the time to build and send it, and the graphics chip's own time to draw it, so the effects can be
 * judged one by one on a handheld. Averages over half a second. Runs only while SHOW FPS is on. The chip's time comes from GL_EXT_disjoint_timer_query,
 * read back a few frames later so nothing waits; a driver without it gives 0 ("no answer"), not a guess.
 */
final class GlTime {
    volatile boolean on;
    /** Milliseconds a frame; gpu is 0 where the driver can't say. */
    volatile float cpu, gpu;

    private static final int TIME_ELAPSED = 0x88BF, DISJOINT = 0x8FBB, N = 8, OVER = 30;
    private final int[] query = new int[N], got = new int[1];
    private boolean can, running, timed; private int put, take, nCpu, nGpu; private double sumCpu, sumGpu; private long t0;

    /** A new GL context. */
    void created() {
        String v = "" + GLES20.glGetString(GLES20.GL_VERSION), x = " " + GLES20.glGetString(GLES20.GL_EXTENSIONS) + " ";
        can = v.contains("OpenGL ES 3") && x.contains("GL_EXT_disjoint_timer_query ");
        put = take = nCpu = nGpu = 0; sumCpu = sumGpu = 0; cpu = gpu = 0; running = false;
        if (can) GLES30.glGenQueries(N, query, 0);
    }
    void begin() {
        running = on;
        if (!on) { cpu = gpu = 0; return; }
        t0 = System.nanoTime();
        timed = can && put - take < N;
        if (timed) GLES30.glBeginQuery(TIME_ELAPSED, query[put % N]);
    }
    void end() {
        if (!running) return;
        if (timed) { GLES30.glEndQuery(TIME_ELAPSED); put++; }
        sumCpu += (System.nanoTime() - t0) / 1e6;
        if (++nCpu >= OVER) { cpu = (float) (sumCpu / nCpu); sumCpu = 0; nCpu = 0; }
        if (!can) return;
        while (take < put) {
            GLES30.glGetQueryObjectuiv(query[take % N], GLES30.GL_QUERY_RESULT_AVAILABLE, got, 0);
            if (got[0] == 0) break;
            GLES30.glGetQueryObjectuiv(query[take % N], GLES30.GL_QUERY_RESULT, got, 0);
            take++;
            sumGpu += (got[0] & 0xFFFFFFFFL) / 1e6; nGpu++;
        }
        if (nGpu >= OVER) {
            GLES20.glGetIntegerv(DISJOINT, got, 0);                     // the chip's clock changed under it: these don't count
            if (got[0] == 0) gpu = (float) (sumGpu / nGpu);
            sumGpu = 0; nGpu = 0;
        }
    }
}
