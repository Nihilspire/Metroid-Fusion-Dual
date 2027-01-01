package com.jack.fusiondual;

import android.opengl.GLES20;
import android.opengl.GLSurfaceView;
import android.opengl.Matrix;

import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.FloatBuffer;

import javax.microedition.khronos.egl.EGL10;
import javax.microedition.khronos.egl.EGLConfig;
import javax.microedition.khronos.egl.EGLContext;
import javax.microedition.khronos.egl.EGLDisplay;
import javax.microedition.khronos.opengles.GL10;

/**
 * Draws what Scene3D builds from each emulated frame: BG3 far back, BG2 and BG1 as solids (one VBO per 64x64 chunk), BG0 as a sheet with
 * the GBA's blend, sprites as thick cut-outs, the HUD flat on top. Terrain textures hold palette indices; the fragment shader looks them
 * up in a palette texture, so palette effects cost one small upload. The shaders and camera are mirrored in tests/scene3d/view.html,
 * which renders the same vertex data in headless Chromium.
 * With any of the effects on (0.23), Fx3D draws the room instead, from the same textures and buffers in the same order; with all of them off nothing
 * here has changed since 0.22.
 * 2D's effects (0.26) come here too, as they need the same art, sprites and GL: flat2d, frame2d. 2D without them is GameView's plain picture, as ever.
 */
final class Renderer3D implements GLSurfaceView.Renderer {
    static final int SNAP = Scene3D.SNAP;

    volatile String camPreset = "tilt";
    /** Added to the preset by the player (R2 / L2 and the 3D menu). */
    volatile float userZoom = 1, userDepth = 1;
    /** LIGHT ON SAMUS: the room in the dark and a light that goes with her, as in Metroid Dual. An option here: Fusion has its own dark rooms. */
    volatile boolean light;
    final Scene3D scene = new Scene3D();
    /** Light, liquids, shadows, vapour, clean edges: the switches are set from the settings. */
    final Fx3D fx = new Fx3D();
    /** SHOW FPS: what a frame costs. */
    final GlTime time = new GlTime();
    private boolean fxNew = true;

    private final Object lock = new Object();
    private byte[] pending = new byte[SNAP], current = new byte[SNAP];
    private final byte[] picPending = new byte[MAX_W * 160 * 2], pic = new byte[MAX_W * 160 * 2];
    /** The widest picture (fusionwide.h's WIDE_MAX). */
    static final int MAX_W = 400;
    private boolean fresh, playRunning;
    private int mapRun;
    private final ByteBuffer picBuf = ByteBuffer.allocateDirect(MAX_W * 160 * 2).order(ByteOrder.nativeOrder());

    /** 2D with effects on (0.26): the finished picture, any width, in the rectangle GameView would give it, and no 3D. */
    volatile boolean flat2d, stretch, integer;
    /** The driver refused 2D's effects (once, on the GL thread): the app goes back to its plain picture. */
    volatile Runnable refused;
    private final byte[] clsPending = new byte[MAX_W * 160], cls = new byte[MAX_W * 160];
    private final ByteBuffer clsBuf = ByteBuffer.allocateDirect(MAX_W * 160).order(ByteOrder.nativeOrder());
    private int pendingW = 240, pendingCls, picW = 240, clsW; private boolean kept;      // the picture's width; its classes' (0: not a room)

    /** One emulated frame: the memory snapshot and the 2D picture (RGB565, 240x160). */
    void submit(byte[] snap, ByteBuffer picture) { submit(snap, picture, 240, null, 0); }
    /** And for 2D's effects: a picture w wide, and what each of its pixels is (Native.wideClass gave cw; 0: not a room). */
    void submit(byte[] snap, ByteBuffer picture, int w, ByteBuffer classes, int cw) {
        synchronized (lock) {
            System.arraycopy(snap, 0, pending, 0, SNAP);
            if (picture != null) { picture.position(0); picture.get(picPending, 0, Math.min(w * 160 * 2, picture.remaining())); picture.position(0); }
            if (classes != null && cw > 0) { classes.position(0); classes.get(clsPending, 0, cw * 160); classes.position(0); }
            pendingW = w; pendingCls = cw;
            fresh = true;
        }
    }
    /** Where a picture w x h goes in a window: left, top, right, bottom. GameView's own rule, for both. A wide one made to the window's shape is a pixel
     *  or two short of it, as its width is even: it fills it. */
    static float[] fit(float W, float H, int w, int h, boolean stretch, boolean integer) {
        if (stretch) return new float[] { 0, 0, W, H };
        float s = Math.min(W / w, H / (float) h);
        if (integer && s >= 1) s = (float) Math.floor(s);
        float gw = w * s, gh = h * s;
        if (w > 240 && !integer && W - gw < 2 * s) gw = W;
        float x = (W - gw) / 2f, y = (H - gh) / 2f;
        return new float[] { Math.round(x), Math.round(y), Math.round(x + gw), Math.round(y + gh) };
    }
    /** WIDE's width for a window: its own shape at 160 rows, even, 240 to MAX_W. */
    static int wideFor(float W, float H, boolean integer) {
        if (W <= 0 || H <= 0) return 240;
        float s = Math.min(W / 240, H / 160);
        s = integer && s >= 1 ? (float) Math.floor(s) : H / 160;
        return Math.max(240, Math.min(MAX_W, (int) (W / s + 0.01f) & ~1));
    }
    /** SHOW FPS's second line, in the 3D view: milliseconds a frame, the phone's own and its graphics chip's. */
    String costs() {
        if (flat && !flat2d || time.cpu == 0) return "";
        return String.format("%s CPU %.1f", flat2d ? "2D" : "3D", time.cpu) + (time.gpu > 0 ? String.format("  GPU %.1f", time.gpu) : "") + " MS" + (fx.any() && fx.broken ? "  NO EFFECTS" : "");
    }
    /** True while the last drawn frame was the flat picture. */
    volatile boolean flat = true;

    private int prog, aPos, aUv, aShade, aKind, uMvp, uTex, uPal, uMask, uMode, uFade, uKeep, uBlend, uLight, uLightOn;
    private int hudTex, picTex;
    /** BG3 has no clear pixel. */
    boolean farSolid;
    int mainTex, midTex, foreTex, farTex, sheetTex, skyTex, palTex, atlasTex, vboDyn, vboFar, vboSheet;     // Fx3D draws with these too
    private int W = 1, H = 1;
    private float pitch = 16, yaw = 0, zoom = 1;
    private boolean camInit;
    private final ByteBuffer rowBuf = ByteBuffer.allocateDirect(Scene3D.TEX * Scene3D.TEX).order(ByteOrder.nativeOrder());
    private final ByteBuffer farBuf = ByteBuffer.allocateDirect(Scene3D.FAR_TEX * Scene3D.FAR_TEX).order(ByteOrder.nativeOrder());
    private final ByteBuffer palBuf = ByteBuffer.allocateDirect(256 * 4).order(ByteOrder.nativeOrder());
    private final ByteBuffer atlasBuf = ByteBuffer.allocateDirect(Scene3D.ATLAS * Scene3D.ATLAS * 4), hudBuf = ByteBuffer.allocateDirect(256 * 256 * 4);
    private FloatBuffer fb = ByteBuffer.allocateDirect((1 << 18) * 4).order(ByteOrder.nativeOrder()).asFloatBuffer();
    private final FloatBuffer hudQuad = ByteBuffer.allocateDirect(6 * 7 * 4).order(ByteOrder.nativeOrder()).asFloatBuffer();

    static final String VS =
        "attribute vec3 aPos; attribute vec2 aUv; attribute float aShade; attribute float aKind;\n" +
        "uniform mat4 uMvp; varying vec2 vUv; varying float vShade; varying float vKind; varying vec2 vWorld;\n" +
        "void main(){ vUv=aUv; vShade=aShade; vKind=aKind; vWorld=aPos.xy; gl_Position=uMvp*vec4(aPos,1.0); }";
    // uMode 0 palette-indexed terrain (kind 0 side face: clear pixels are a dark crevice; kind 2 front: cut out), 1 RGBA sprite (kind 5: cut by
    // the BG1 mask), 2 flat HUD / picture, 3 BG0 / BG3 sheet with the GBA's blend: src * EVA + dst * EVB.
    static final String FS =
        "precision highp float;\n" +
        "varying vec2 vUv; varying float vShade; varying float vKind; varying vec2 vWorld;\n" +
        "uniform sampler2D uTex; uniform sampler2D uPal; uniform sampler2D uMask; uniform int uMode;\n" +
        "uniform vec4 uFade, uKeep; uniform vec2 uBlend; uniform vec3 uLight; uniform float uLightOn;\n" +
        "float faded(vec2 p){ return p.x > uKeep.x && p.x < uKeep.z && p.y > uKeep.y && p.y < uKeep.w ? 0.0 : uFade.a; }\n" +
        "vec3 fx(vec3 c){\n" +
        "  if (uLightOn > 0.5) c *= mix(1.15, 0.3, smoothstep(24.0, 160.0, distance(vWorld, uLight.xy) / uLight.z));\n" +
        "  return mix(c, uFade.rgb, faded(vWorld)); }\n" +
        "bool bg1(){ float m = floor(texture2D(uMask, vec2(vWorld.x, -vWorld.y) / 1024.0).r * 255.0 + 0.5); return mod(m, 16.0) > 0.5; }\n" +
        "void main(){\n" +
        "  if (uMode == 2) { vec4 h = texture2D(uTex, vUv); if (h.a < 0.5) discard; gl_FragColor = vec4(h.rgb, 1.0); return; }\n" +
        "  if (uMode == 1) {\n" +
        "    vec4 c = texture2D(uTex, vUv); if (c.a < 0.5) discard;\n" +
        "    if (vKind > 4.5 && bg1()) discard;\n" +
        "    gl_FragColor = vec4(fx(c.rgb * vShade), 1.0); return;\n" +
        "  }\n" +
        "  float i = floor(texture2D(uTex, vUv).r * 255.0 + 0.5);\n" +
        "  vec4 p = texture2D(uPal, vec2((i + 0.5) / 256.0, 0.5));\n" +
        "  if (uMode == 3) {\n" +
        "    if (p.a < 0.5) discard;\n" +
        "    if (vKind > 4.5 && bg1()) discard;\n" +
        "    gl_FragColor = vec4(fx(p.rgb) * uBlend.x, uBlend.y); return;\n" +
        "  }\n" +
        "  if (p.a < 0.5) { if (vKind > 0.5) discard; p.rgb = vec3(0.035, 0.035, 0.055); }\n" +
        "  gl_FragColor = vec4(fx(p.rgb * vShade), 1.0);\n" +
        "}";

    @Override public void onSurfaceCreated(GL10 unused, EGLConfig cfg) {
        fxNew = true; time.created();
        prog = GLES20.glCreateProgram();
        GLES20.glAttachShader(prog, shader(GLES20.GL_VERTEX_SHADER, VS));
        GLES20.glAttachShader(prog, shader(GLES20.GL_FRAGMENT_SHADER, FS));
        GLES20.glLinkProgram(prog);
        aPos = GLES20.glGetAttribLocation(prog, "aPos"); aUv = GLES20.glGetAttribLocation(prog, "aUv");
        aShade = GLES20.glGetAttribLocation(prog, "aShade"); aKind = GLES20.glGetAttribLocation(prog, "aKind");
        uMvp = GLES20.glGetUniformLocation(prog, "uMvp"); uTex = GLES20.glGetUniformLocation(prog, "uTex");
        uPal = GLES20.glGetUniformLocation(prog, "uPal"); uMask = GLES20.glGetUniformLocation(prog, "uMask");
        uMode = GLES20.glGetUniformLocation(prog, "uMode");
        uFade = GLES20.glGetUniformLocation(prog, "uFade"); uKeep = GLES20.glGetUniformLocation(prog, "uKeep"); uBlend = GLES20.glGetUniformLocation(prog, "uBlend");
        uLight = GLES20.glGetUniformLocation(prog, "uLight"); uLightOn = GLES20.glGetUniformLocation(prog, "uLightOn");
        // For a device check (adb logcat -s FusionDual): what CONFIG got. Sprite fronts no longer need the depth buffer (drawSprites).
        int[] db = new int[1];
        GLES20.glGetIntegerv(GLES20.GL_DEPTH_BITS, db, 0);
        android.util.Log.i("FusionDual", "3D view: depth buffer " + db[0] + " bits, " + GLES20.glGetString(GLES20.GL_RENDERER));
        int[] t = new int[10], b = new int[3];
        GLES20.glGenTextures(10, t, 0);
        mainTex = t[0]; midTex = t[1]; foreTex = t[2]; farTex = t[3]; palTex = t[4]; atlasTex = t[5]; hudTex = t[6]; picTex = t[7]; sheetTex = t[8]; skyTex = t[9];
        GLES20.glGenBuffers(3, b, 0);
        vboDyn = b[0]; vboFar = b[1]; vboSheet = b[2];
        GLES20.glPixelStorei(GLES20.GL_UNPACK_ALIGNMENT, 1);
        for (int id : new int[] { mainTex, midTex, foreTex }) tex(id, GLES20.GL_LUMINANCE, Scene3D.TEX, Scene3D.TEX, true);
        tex(farTex, GLES20.GL_LUMINANCE, Scene3D.FAR_TEX, Scene3D.FAR_TEX, true);
        tex(sheetTex, GLES20.GL_LUMINANCE, Scene3D.FAR_TEX, Scene3D.FAR_TEX, true);
        tex(palTex, GLES20.GL_RGBA, 256, 1, false);
        tex(skyTex, GLES20.GL_RGBA, 1, 256, false);
        tex(atlasTex, GLES20.GL_RGBA, Scene3D.ATLAS, Scene3D.ATLAS, false);
        tex(hudTex, GLES20.GL_RGBA, 256, 256, false);
        GLES20.glBindTexture(GLES20.GL_TEXTURE_2D, picTex);
        GLES20.glTexImage2D(GLES20.GL_TEXTURE_2D, 0, GLES20.GL_RGB, 256, 256, 0, GLES20.GL_RGB, GLES20.GL_UNSIGNED_SHORT_5_6_5, null);
        params(false);
        // a new GL context: every VBO and texture has to be sent again
        Scene3D s = scene;
        for (Scene3D.Layer l : s.layers()) {
            for (Scene3D.Chunk c : l.chunks.values()) { c.slot = -1; c.upload = c.n > 0; }
            l.freed.clear(); l.full = true;
        }
        s.palChanged = s.farChanged = s.sheetChanged = s.skyChanged = s.atlasChanged = s.hudChanged = true;
    }
    private static void tex(int id, int fmt, int w, int h, boolean repeat) {
        GLES20.glBindTexture(GLES20.GL_TEXTURE_2D, id);
        GLES20.glTexImage2D(GLES20.GL_TEXTURE_2D, 0, fmt, w, h, 0, fmt, GLES20.GL_UNSIGNED_BYTE, null);
        params(repeat);
    }
    private static void params(boolean repeat) {
        GLES20.glTexParameteri(GLES20.GL_TEXTURE_2D, GLES20.GL_TEXTURE_MIN_FILTER, GLES20.GL_NEAREST);
        GLES20.glTexParameteri(GLES20.GL_TEXTURE_2D, GLES20.GL_TEXTURE_MAG_FILTER, GLES20.GL_NEAREST);
        int w = repeat ? GLES20.GL_REPEAT : GLES20.GL_CLAMP_TO_EDGE;
        GLES20.glTexParameteri(GLES20.GL_TEXTURE_2D, GLES20.GL_TEXTURE_WRAP_S, w);
        GLES20.glTexParameteri(GLES20.GL_TEXTURE_2D, GLES20.GL_TEXTURE_WRAP_T, w);
    }
    private static int shader(int type, String src) {
        int s = GLES20.glCreateShader(type);
        GLES20.glShaderSource(s, src);
        GLES20.glCompileShader(s);
        return s;
    }

    @Override public void onSurfaceChanged(GL10 unused, int w, int h) { W = Math.max(1, w); H = Math.max(1, h); GLES20.glViewport(0, 0, W, H); }

    /** Camera presets: pitch above the wall's normal, turn, zoom. The same numbers as the Zero Mission render sheets. */
    static float[] preset(String n) {
        switch (n) {
            case "diorama": return new float[] { 30, -24, 0.92f };
            case "low": return new float[] { -10, 18, 1.05f };
            case "far": return new float[] { 22, 0, 0.62f };
            case "hero": return new float[] { 20, 30, 0.78f };
            default: return new float[] { 16, 0, 1 };   // tilt
        }
    }
    static final float NEAR = 40, FAR = 3000, FOV = 32;
    static final GLSurfaceView.EGLConfigChooser CONFIG = new GLSurfaceView.EGLConfigChooser() {
        public EGLConfig chooseConfig(EGL10 egl, EGLDisplay dpy) {
            for (int depth : new int[] { 24, 16 }) for (int es : new int[] { 0x44 /* 2 and 3 */, 4 /* EGL_OPENGL_ES2_BIT */ }) {
                int[] spec = { EGL10.EGL_RED_SIZE, 8, EGL10.EGL_GREEN_SIZE, 8, EGL10.EGL_BLUE_SIZE, 8, EGL10.EGL_ALPHA_SIZE, 8,
                               EGL10.EGL_DEPTH_SIZE, depth, EGL10.EGL_RENDERABLE_TYPE, es, EGL10.EGL_NONE };
                EGLConfig[] cfg = new EGLConfig[1];
                int[] n = new int[1];
                if (egl.eglChooseConfig(dpy, spec, cfg, 1, n) && n[0] > 0) return cfg[0];
            }
            throw new IllegalArgumentException("no EGL config");
        }
    };
    /** GLES 3 where the device has it (Fx3D's multisampling), else 2. This renderer's own shaders and calls are GLES 2's, which 3 takes as they are. */
    static final GLSurfaceView.EGLContextFactory CONTEXT = new GLSurfaceView.EGLContextFactory() {
        public EGLContext createContext(EGL10 egl, EGLDisplay dpy, EGLConfig cfg) {
            EGLContext c = null;
            for (int v = 3; v >= 2; v--) {
                c = egl.eglCreateContext(dpy, cfg, EGL10.EGL_NO_CONTEXT, new int[] { 0x3098 /* EGL_CONTEXT_CLIENT_VERSION */, v, EGL10.EGL_NONE });
                if (c != null && c != EGL10.EGL_NO_CONTEXT) break;
                egl.eglGetError();
            }
            return c;
        }
        public void destroyContext(EGL10 egl, EGLDisplay dpy, EGLContext c) { egl.eglDestroyContext(dpy, c); }
    };

    /** Where the last mvp looks from. The GL thread's. */
    private static final float[] eye = new float[3];
    /** Looking at the wall from in front, raised by pitch degrees and turned by yaw. World: x right, y up, z toward the viewer. */
    static float[] mvp(int W, int H, float pitch, float yaw, float zoom, float cx, float cy) {
        float asp = W / (float) H;
        float halfH = Math.max(80f, 120f / asp) / zoom;
        float dist = halfH / (float) Math.tan(Math.toRadians(FOV / 2)) + 16;
        double p = Math.toRadians(pitch), y = Math.toRadians(yaw);
        float ex = cx + (float) (dist * Math.sin(y) * Math.cos(p)), ey = cy + (float) (dist * Math.sin(p)), ez = (float) (dist * Math.cos(y) * Math.cos(p));
        float[] proj = new float[16], view = new float[16], out = new float[16];
        eye[0] = ex; eye[1] = ey; eye[2] = ez;
        Matrix.perspectiveM(proj, 0, FOV, asp, NEAR, FAR);
        Matrix.setLookAtM(view, 0, ex, ey, ez, cx, cy, 0, 0, 1, 0);
        Matrix.multiplyMM(out, 0, proj, 0, view, 0);
        return out;
    }

    @Override public void onDrawFrame(GL10 unused) { time.begin(); frame(); time.end(); }
    private void frame() {
        boolean newPic = false;
        synchronized (lock) {
            if (fresh) {
                byte[] t = current; current = pending; pending = t; fresh = false;
                picW = pendingW; clsW = pendingCls;
                System.arraycopy(picPending, 0, pic, 0, picW * 160 * 2); newPic = true;
                if (clsW > 0) System.arraycopy(clsPending, 0, cls, 0, clsW * 160);
                playRunning = true;
            }
        }
        if (flat2d) { frame2d(newPic || !kept); return; }
        kept = false;
        Scene3D s = scene;
        float[] pr = preset(camPreset);
        if (!camInit) { pitch = pr[0]; yaw = pr[1]; zoom = pr[2]; camInit = true; }
        float ease = 0.14f;
        pitch += (pr[0] - pitch) * ease; yaw += (pr[1] - yaw) * ease; zoom += (pr[2] - zoom) * ease;
        float z = zoom * userZoom;
        s.setCamera(W, H, pitch, yaw, z, userDepth);
        boolean lit = light;
        s.skyDim = lit ? 0.3f : 1;
        boolean fancy = fx.any() && (fxNew || !fx.broken);
        s.pad = fancy && fx.maps() ? Fx3D.PAD : 0;

        boolean ok = playRunning && s.build(current);
        if (s.portrait || s.elevator) lit = false;
        mapRun = ok ? mapRun + 1 : 0;
        if (!(ok && (mapRun >= 3 || s.elevator || s.portrait || s.passage))) { drawFlat(newPic); return; }
        flat = false;

        GLES20.glPixelStorei(GLES20.GL_UNPACK_ALIGNMENT, 1);
        upload(s);

        float[] m = s.portrait ? mvp(W, H, pitch * .24f, yaw * .24f, 1.14f, 120, -80)
                : mvp(W, H, pitch, yaw, z, s.camX + 120, -(s.camY + 80));
        float[] sc = new float[16], o2 = new float[16];
        Matrix.setIdentityM(sc, 0); sc[10] = userDepth;
        Matrix.multiplyMM(o2, 0, m, 0, sc, 0);
        m = o2;

        int sky = s.skyRgb;
        float dim = s.skyDim;
        float[] back = { mixFade(((sky >> 16) & 255) / 255f * dim, s.fadeR, s), mixFade(((sky >> 8) & 255) / 255f * dim, s.fadeG, s), mixFade((sky & 255) / 255f * dim, s.fadeB, s) };
        sendFar(s);
        if (fancy && !s.portrait) {                               // the cutaway portrait is a picture of its own: as it was
            if (fxNew) { fxNew = false; fx.created(); }
            if (fx.draw(this, s, m, eye[0], eye[1], eye[2] / Math.max(0.05f, userDepth), lit, W, H, back)) {
                GLES20.glUseProgram(prog);
                flatQuad(hudTex, 240f / 256f, 160f / 256f);
                return;
            }
        }
        GLES20.glClearColor(back[0], back[1], back[2], 1);
        GLES20.glClear(GLES20.GL_COLOR_BUFFER_BIT | GLES20.GL_DEPTH_BUFFER_BIT);
        GLES20.glEnable(GLES20.GL_DEPTH_TEST);
        GLES20.glDepthFunc(GLES20.GL_LESS);
        GLES20.glDepthMask(true);
        GLES20.glDisable(GLES20.GL_CULL_FACE);
        GLES20.glDisable(GLES20.GL_BLEND);
        GLES20.glUseProgram(prog);
        if (s.skyGrad) drawSky();
        GLES20.glUniformMatrix4fv(uMvp, 1, false, m, 0);
        GLES20.glUniform1i(uTex, 0); GLES20.glUniform1i(uPal, 1); GLES20.glUniform1i(uMask, 2);
        GLES20.glUniform4f(uFade, s.fadeR, s.fadeG, s.fadeB, s.fadeA); GLES20.glUniform4f(uKeep, s.keep[0], s.keep[1], s.keep[2], s.keep[3]);
        GLES20.glUniform2f(uBlend, 1, 0);
        GLES20.glUniform1f(uLightOn, lit ? 1 : 0);
        GLES20.glActiveTexture(GLES20.GL_TEXTURE1); GLES20.glBindTexture(GLES20.GL_TEXTURE_2D, palTex);
        GLES20.glActiveTexture(GLES20.GL_TEXTURE2); GLES20.glBindTexture(GLES20.GL_TEXTURE_2D, mainTex);
        GLES20.glActiveTexture(GLES20.GL_TEXTURE0);
        GLES20.glUniform1i(uMode, 0);

        // BG3. It's drawn bigger, further back: the light's place and reach are too, so it stays over Samus.
        float lcx = s.camX + 120, lcy = -(s.camY + 80), fk = s.farScale;
        GLES20.glUniform3f(uLight, lcx + s.farOx + (s.lightX - lcx) * fk, lcy + s.farOy + (s.lightY - lcy) * fk, fk);
        if (s.farOn) {
            GLES20.glBindTexture(GLES20.GL_TEXTURE_2D, farTex);
            GLES20.glBindBuffer(GLES20.GL_ARRAY_BUFFER, vboFar);
            attribs();
            boolean blend = s.farBlendDst > 0 || s.farBlendSrc < 1;
            if (blend) { GLES20.glUniform1i(uMode, 3); GLES20.glUniform2f(uBlend, s.farBlendSrc, s.farBlendDst); GLES20.glEnable(GLES20.GL_BLEND); GLES20.glBlendFunc(GLES20.GL_ONE, GLES20.GL_SRC_ALPHA); }
            GLES20.glDrawArrays(GLES20.GL_TRIANGLES, 0, 6);
            if (blend) { GLES20.glDisable(GLES20.GL_BLEND); GLES20.glUniform1i(uMode, 0); }
        }
        GLES20.glUniform3f(uLight, s.lightX, s.lightY, 1);
        if (s.foreSlot == 3) drawFore(s);
        if (s.nDeep > s.nWall) {                                  // the sprites the game keeps behind BG2: BG2 and BG1 paint over them
            GLES20.glDisable(GLES20.GL_DEPTH_TEST);
            drawSprites(s.nWall, s.fDeep, s.nDeep);
            GLES20.glEnable(GLES20.GL_DEPTH_TEST);
        }
        boolean midBlend = s.midDst > 0 || s.midSrc < 1;
        if (midBlend) { GLES20.glUniform1i(uMode, 3); GLES20.glUniform2f(uBlend, s.midSrc, s.midDst); GLES20.glEnable(GLES20.GL_BLEND); GLES20.glBlendFunc(GLES20.GL_ONE, GLES20.GL_SRC_ALPHA); GLES20.glDepthMask(false); }
        drawLayer(s.mid, midTex);
        if (midBlend) { GLES20.glDisable(GLES20.GL_BLEND); GLES20.glDepthMask(true); GLES20.glUniform1i(uMode, 0); }
        drawLayer(s.main, mainTex);
        if (s.foreWall) drawFore(s);
        drawWall(s);
        drawWaterTop(s);

        // sprites: their own depth pass, so they stay in front of the terrain as the 2D picture has them. BG0 goes between the ones behind
        // it and the ones in front of it.
        GLES20.glClear(GLES20.GL_DEPTH_BUFFER_BIT);
        drawSprites(s.nDeep, s.fBehind, s.nBehind);
        if (s.foreSlot == 1 && !s.foreWall) {
            GLES20.glDisable(GLES20.GL_DEPTH_TEST);
            drawFore(s);
            GLES20.glEnable(GLES20.GL_DEPTH_TEST);
        }
        drawSprites(s.nBehind, s.fFront, s.nSprites);
        flatQuad(hudTex, 240f / 256f, 160f / 256f);
    }
    /** 2D with effects: the game's own picture, and Fx3D.flat over it. */
    private void frame2d(boolean newPic) {
        Scene3D s = scene;
        flat = true; mapRun = 0; s.skyDim = 1;
        s.setCamera(picW, 160, 0, 0, 1, 1);
        s.pad = fx.maps() ? Fx3D.PAD : 0;
        boolean room = fx.maps() && clsW == picW && playRunning && s.build(current) && !s.portrait && !s.passage;
        if (room) { GLES20.glPixelStorei(GLES20.GL_UNPACK_ALIGNMENT, 1); GLES20.glActiveTexture(GLES20.GL_TEXTURE0); upload(s); sendFar(s); }
        if (fxNew) { fxNew = false; fx.created(); kept = false; }
        if (newPic || !kept) { picBuf.clear(); picBuf.put(pic, 0, picW * 160 * 2); picBuf.position(0); clsBuf.clear(); if (clsW > 0) clsBuf.put(cls, 0, clsW * 160); clsBuf.position(0); }
        boolean was = fx.broken;
        if (!fx.flat(this, s, room, picBuf, clsBuf, picW, newPic || !kept, fit(W, H, picW, 160, stretch, integer), W, H) && !was && refused != null) refused.run();
        kept = true;
    }
    private void sendFar(Scene3D s) {
        if (!s.farOn) return;
        GLES20.glBindBuffer(GLES20.GL_ARRAY_BUFFER, vboFar);
        GLES20.glBufferData(GLES20.GL_ARRAY_BUFFER, 6 * Scene3D.STRIDE * 4, floats(s.farQuad, 6 * Scene3D.STRIDE), GLES20.GL_STREAM_DRAW);
    }
    /** The gradient backdrop, line for line down the view. */
    private void drawSky() {
        float v = 160f / 256f;
        float[] q = { -1, -1, 0, 0, v, 1, 2,  1, -1, 0, 1, v, 1, 2,  1, 1, 0, 1, 0, 1, 2,
                      -1, -1, 0, 0, v, 1, 2,  1, 1, 0, 1, 0, 1, 2,  -1, 1, 0, 0, 0, 1, 2 };
        float[] id = new float[16];
        Matrix.setIdentityM(id, 0);
        int stride = 7 * 4;
        hudQuad.clear(); hudQuad.put(q); hudQuad.position(0);
        GLES20.glBindBuffer(GLES20.GL_ARRAY_BUFFER, 0);
        GLES20.glEnableVertexAttribArray(aPos); GLES20.glEnableVertexAttribArray(aUv); GLES20.glEnableVertexAttribArray(aShade); GLES20.glEnableVertexAttribArray(aKind);
        GLES20.glVertexAttribPointer(aPos, 3, GLES20.GL_FLOAT, false, stride, hudQuad);
        hudQuad.position(3); GLES20.glVertexAttribPointer(aUv, 2, GLES20.GL_FLOAT, false, stride, hudQuad);
        hudQuad.position(5); GLES20.glVertexAttribPointer(aShade, 1, GLES20.GL_FLOAT, false, stride, hudQuad);
        hudQuad.position(6); GLES20.glVertexAttribPointer(aKind, 1, GLES20.GL_FLOAT, false, stride, hudQuad);
        GLES20.glDisable(GLES20.GL_DEPTH_TEST);
        GLES20.glUniformMatrix4fv(uMvp, 1, false, id, 0);
        GLES20.glActiveTexture(GLES20.GL_TEXTURE0); GLES20.glBindTexture(GLES20.GL_TEXTURE_2D, skyTex);
        GLES20.glUniform1i(uTex, 0); GLES20.glUniform1i(uMode, 2);
        GLES20.glDrawArrays(GLES20.GL_TRIANGLES, 0, 6);
        GLES20.glEnable(GLES20.GL_DEPTH_TEST);
    }
    /** One group of sprites (Scene3D.buildSprites): vertices first..faces are their sides, faces..end their fronts in the game's order. The sides
     *  go in by depth, pushed back a little so a front just ahead of them wins. Then the fronts, each over the ones before whatever the depth buffer
     *  says: they all sit within a unit of each other, 1/128 apart, and on the Pocket Duo the depth buffer let a sprite behind show through Samus in
     *  dots (0.13: the navigation console, the data room's panels, her ship). A front is never behind a side it covers by more than that, so the
     *  picture is the same. The fronts still write depth, for the next group's sides. */
    private void drawSprites(int first, int faces, int end) {
        if (end <= first) return;
        GLES20.glUniform1i(uMode, 1);
        GLES20.glBindTexture(GLES20.GL_TEXTURE_2D, atlasTex);
        GLES20.glBindBuffer(GLES20.GL_ARRAY_BUFFER, vboDyn);
        attribs();
        if (faces > first) {
            GLES20.glEnable(GLES20.GL_POLYGON_OFFSET_FILL);
            GLES20.glPolygonOffset(1, 4);
            GLES20.glDrawArrays(GLES20.GL_TRIANGLES, first, faces - first);
            GLES20.glDisable(GLES20.GL_POLYGON_OFFSET_FILL);
        }
        GLES20.glDepthFunc(GLES20.GL_ALWAYS);
        GLES20.glDrawArrays(GLES20.GL_TRIANGLES, faces, end - faces);
        GLES20.glDepthFunc(GLES20.GL_LESS);
        GLES20.glUniform1i(uMode, 0);
    }
    /** The sprites painted on BG2's wall (Scene3D.nWall, 0.16: the elevator rooms' flashing numbers), on BG2's face: tested against the terrain's
     *  depth, so BG1 covers them where it's in front from any camera, and over each other in the game's order (they write no depth). */
    private void drawWall(Scene3D s) {
        if (s.nWall <= 0) return;
        GLES20.glUniform1i(uMode, 1);
        GLES20.glActiveTexture(GLES20.GL_TEXTURE0);
        GLES20.glBindTexture(GLES20.GL_TEXTURE_2D, atlasTex);
        GLES20.glBindBuffer(GLES20.GL_ARRAY_BUFFER, vboDyn);
        attribs();
        GLES20.glDepthMask(false);
        GLES20.glDrawArrays(GLES20.GL_TRIANGLES, 0, s.nWall);
        GLES20.glDepthMask(true);
        GLES20.glUniform1i(uMode, 0);
    }
    private static float mixFade(float c, float f, Scene3D s) { return c + (f - c) * s.fadeA; }

    private void drawFore(Scene3D s) {
        if (s.sheetOn) { drawSheet(s, 0, s.nSheet); return; }
        if (!s.fore.on || s.fore.active.isEmpty()) return;
        boolean blend = s.foreDst > 0 || s.foreSrc < 1;
        GLES20.glUniform1i(uMode, 3);
        GLES20.glUniform2f(uBlend, s.foreSrc, s.foreDst);
        if (blend) { GLES20.glEnable(GLES20.GL_BLEND); GLES20.glBlendFunc(GLES20.GL_ONE, GLES20.GL_SRC_ALPHA); GLES20.glDepthMask(false); }
        drawLayer(s.fore, foreTex);
        if (blend) { GLES20.glDisable(GLES20.GL_BLEND); GLES20.glDepthMask(true); }
        GLES20.glUniform1i(uMode, 0);
    }
    private void drawSheet(Scene3D s, int first, int n) {
        if (n <= 0) return;
        boolean blend = s.foreDst > 0 || s.foreSrc < 1;
        GLES20.glUniform1i(uMode, 3);
        GLES20.glUniform2f(uBlend, s.foreSrc, s.foreDst);
        if (blend) { GLES20.glEnable(GLES20.GL_BLEND); GLES20.glBlendFunc(GLES20.GL_ONE, GLES20.GL_SRC_ALPHA); GLES20.glDepthMask(false); }
        GLES20.glBindTexture(GLES20.GL_TEXTURE_2D, sheetTex);
        GLES20.glBindBuffer(GLES20.GL_ARRAY_BUFFER, vboSheet);
        attribs();
        GLES20.glDrawArrays(GLES20.GL_TRIANGLES, first, n);
        if (blend) { GLES20.glDisable(GLES20.GL_BLEND); GLES20.glDepthMask(true); }
        GLES20.glUniform1i(uMode, 0);
    }
    /** The water's top goes in with the walls' depth, so they stand in it. */
    private void drawWaterTop(Scene3D s) {
        if (s.sheetOn && s.nTop > 0) drawSheet(s, s.nSheet, s.nTop);
    }
    private void drawLayer(Scene3D.Layer l, int tex) {
        if (!l.on) return;
        GLES20.glBindTexture(GLES20.GL_TEXTURE_2D, tex);
        for (int i = 0, n = l.active.size(); i < n; i++) {
            Scene3D.Chunk c = l.active.get(i);
            if (c.slot < 0) continue;
            GLES20.glBindBuffer(GLES20.GL_ARRAY_BUFFER, c.slot);
            attribs();
            GLES20.glDrawArrays(GLES20.GL_TRIANGLES, 0, c.n);
        }
    }

    private void upload(Scene3D s) {
        if (s.palChanged) {
            palBuf.clear(); palBuf.put(s.pal); palBuf.position(0);
            GLES20.glBindTexture(GLES20.GL_TEXTURE_2D, palTex);
            GLES20.glTexSubImage2D(GLES20.GL_TEXTURE_2D, 0, 0, 0, 256, 1, GLES20.GL_RGBA, GLES20.GL_UNSIGNED_BYTE, palBuf);
            s.palChanged = false;
        }
        layerUpload(s.main, mainTex); layerUpload(s.mid, midTex); layerUpload(s.fore, foreTex);
        if (s.farChanged) {
            farBuf.clear(); farBuf.put(s.farTex); farBuf.position(0);
            GLES20.glBindTexture(GLES20.GL_TEXTURE_2D, farTex);
            GLES20.glTexSubImage2D(GLES20.GL_TEXTURE_2D, 0, 0, 0, Scene3D.FAR_TEX, Scene3D.FAR_TEX, GLES20.GL_LUMINANCE, GLES20.GL_UNSIGNED_BYTE, farBuf);
            s.farChanged = false;
            farSolid = true;
            for (byte b : s.farTex) if ((b & 15) == 0) { farSolid = false; break; }
        }
        if (s.skyChanged) {
            palBuf.clear(); palBuf.put(s.skyTex); palBuf.position(0);
            GLES20.glBindTexture(GLES20.GL_TEXTURE_2D, skyTex);
            GLES20.glTexSubImage2D(GLES20.GL_TEXTURE_2D, 0, 0, 0, 1, 256, GLES20.GL_RGBA, GLES20.GL_UNSIGNED_BYTE, palBuf);
            s.skyChanged = false;
        }
        if (s.sheetChanged) {
            farBuf.clear(); farBuf.put(s.sheetTex); farBuf.position(0);
            GLES20.glBindTexture(GLES20.GL_TEXTURE_2D, sheetTex);
            GLES20.glTexSubImage2D(GLES20.GL_TEXTURE_2D, 0, 0, 0, Scene3D.FAR_TEX, Scene3D.FAR_TEX, GLES20.GL_LUMINANCE, GLES20.GL_UNSIGNED_BYTE, farBuf);
            s.sheetChanged = false;
        }
        if (s.sheetOn) {
            int n = (s.nSheet + s.nTop) * Scene3D.STRIDE;
            GLES20.glBindBuffer(GLES20.GL_ARRAY_BUFFER, vboSheet);
            GLES20.glBufferData(GLES20.GL_ARRAY_BUFFER, n * 4, floats(s.sheet, n), GLES20.GL_STREAM_DRAW);
        }
        if (s.atlasChanged) {
            int n = s.atlasH * Scene3D.ATLAS * 4;
            atlasBuf.clear(); atlasBuf.put(s.atlas, 0, n); atlasBuf.position(0);
            GLES20.glBindTexture(GLES20.GL_TEXTURE_2D, atlasTex);
            GLES20.glTexSubImage2D(GLES20.GL_TEXTURE_2D, 0, 0, 0, Scene3D.ATLAS, s.atlasH, GLES20.GL_RGBA, GLES20.GL_UNSIGNED_BYTE, atlasBuf);
            s.atlasChanged = false;
        }
        if (s.hudChanged) {
            hudBuf.clear(); hudBuf.put(s.hud); hudBuf.position(0);
            GLES20.glBindTexture(GLES20.GL_TEXTURE_2D, hudTex);
            GLES20.glTexSubImage2D(GLES20.GL_TEXTURE_2D, 0, 0, 0, 256, 256, GLES20.GL_RGBA, GLES20.GL_UNSIGNED_BYTE, hudBuf);
            s.hudChanged = false;
        }
        GLES20.glBindBuffer(GLES20.GL_ARRAY_BUFFER, vboDyn);
        FloatBuffer b = floats(s.dyn, s.nSprites * Scene3D.STRIDE);
        GLES20.glBufferData(GLES20.GL_ARRAY_BUFFER, s.nSprites * Scene3D.STRIDE * 4, b, GLES20.GL_STREAM_DRAW);
    }
    private void layerUpload(Scene3D.Layer l, int tex) {
        if (!l.freed.isEmpty()) {
            int[] id = new int[1];
            for (Scene3D.Chunk c : l.freed) if (c.slot >= 0) { id[0] = c.slot; GLES20.glDeleteBuffers(1, id, 0); c.slot = -1; }
            l.freed.clear();
        }
        // rows of the texture that changed since last frame (or all of it after a new context)
        int y0 = l.full ? 0 : l.y0, y1 = l.full ? Scene3D.TEX : Math.min(Scene3D.TEX, l.y1);
        if (y1 > y0) {
            rowBuf.clear(); rowBuf.put(l.tex, y0 * Scene3D.TEX, (y1 - y0) * Scene3D.TEX); rowBuf.position(0);
            GLES20.glBindTexture(GLES20.GL_TEXTURE_2D, tex);
            GLES20.glTexSubImage2D(GLES20.GL_TEXTURE_2D, 0, 0, y0, Scene3D.TEX, y1 - y0, GLES20.GL_LUMINANCE, GLES20.GL_UNSIGNED_BYTE, rowBuf);
        }
        l.full = false; l.y0 = Scene3D.TEX; l.y1 = -1;
        int[] id = new int[1];
        for (Scene3D.Chunk c : l.chunks.values()) {
            if (!c.upload) continue;
            c.upload = false;
            if (c.slot < 0) { if (c.n == 0) continue; GLES20.glGenBuffers(1, id, 0); c.slot = id[0]; }
            GLES20.glBindBuffer(GLES20.GL_ARRAY_BUFFER, c.slot);
            FloatBuffer b = floats(c.v, c.n * Scene3D.STRIDE);
            GLES20.glBufferData(GLES20.GL_ARRAY_BUFFER, c.n * Scene3D.STRIDE * 4, b, GLES20.GL_STATIC_DRAW);
        }
    }
    private FloatBuffer floats(float[] a, int n) {
        if (fb.capacity() < n) fb = ByteBuffer.allocateDirect((n + (n >> 2)) * 4).order(ByteOrder.nativeOrder()).asFloatBuffer();
        fb.clear(); fb.put(a, 0, n); fb.position(0);
        return fb;
    }
    private void attribs() {
        int stride = Scene3D.STRIDE * 4;
        GLES20.glEnableVertexAttribArray(aPos); GLES20.glVertexAttribPointer(aPos, 3, GLES20.GL_FLOAT, false, stride, 0);
        GLES20.glEnableVertexAttribArray(aUv); GLES20.glVertexAttribPointer(aUv, 2, GLES20.GL_FLOAT, false, stride, 12);
        GLES20.glEnableVertexAttribArray(aShade); GLES20.glVertexAttribPointer(aShade, 1, GLES20.GL_FLOAT, false, stride, 20);
        GLES20.glEnableVertexAttribArray(aKind); GLES20.glVertexAttribPointer(aKind, 1, GLES20.GL_FLOAT, false, stride, 24);
    }

    /** The plain 2D picture in the 3:2 rectangle (same place the HUD layer goes). */
    private void drawFlat(boolean newPic) {
        flat = true;
        GLES20.glPixelStorei(GLES20.GL_UNPACK_ALIGNMENT, 1);
        GLES20.glBindTexture(GLES20.GL_TEXTURE_2D, picTex);
        if (newPic) {
            picBuf.clear(); picBuf.put(pic, 0, 240 * 160 * 2); picBuf.position(0);
            GLES20.glTexSubImage2D(GLES20.GL_TEXTURE_2D, 0, 0, 0, 240, 160, GLES20.GL_RGB, GLES20.GL_UNSIGNED_SHORT_5_6_5, picBuf);
        }
        GLES20.glClearColor(0, 0, 0, 1);
        GLES20.glClear(GLES20.GL_COLOR_BUFFER_BIT | GLES20.GL_DEPTH_BUFFER_BIT);
        GLES20.glUseProgram(prog);
        flatQuad(picTex, 240f / 256f, 160f / 256f);
    }

    private void flatQuad(int tex, float u, float v) {
        int stride = 7 * 4;
        float asp = 240f / 160f, rw = W, rh = W / asp;
        if (rh > H) { rh = H; rw = H * asp; }
        float rx = (W - rw) / 2, ry = (H - rh) / 2;
        float[] ortho = new float[16], sc = new float[16], o2 = new float[16];
        Matrix.orthoM(ortho, 0, 0, W, H, 0, -1, 1);
        Matrix.setIdentityM(sc, 0);
        sc[0] = rw / 240f; sc[5] = rh / 160f; sc[12] = rx; sc[13] = ry;
        Matrix.multiplyMM(o2, 0, ortho, 0, sc, 0);
        float[] hq = { 0, 160, 0, 0, v, 1, 4,  240, 160, 0, u, v, 1, 4,  240, 0, 0, u, 0, 1, 4,
                       0, 160, 0, 0, v, 1, 4,  240, 0, 0, u, 0, 1, 4,  0, 0, 0, 0, 0, 1, 4 };
        hudQuad.clear(); hudQuad.put(hq); hudQuad.position(0);
        GLES20.glBindBuffer(GLES20.GL_ARRAY_BUFFER, 0);
        GLES20.glEnableVertexAttribArray(aPos); GLES20.glEnableVertexAttribArray(aUv);
        GLES20.glEnableVertexAttribArray(aShade); GLES20.glEnableVertexAttribArray(aKind);
        GLES20.glVertexAttribPointer(aPos, 3, GLES20.GL_FLOAT, false, stride, hudQuad);
        hudQuad.position(3); GLES20.glVertexAttribPointer(aUv, 2, GLES20.GL_FLOAT, false, stride, hudQuad);
        hudQuad.position(5); GLES20.glVertexAttribPointer(aShade, 1, GLES20.GL_FLOAT, false, stride, hudQuad);
        hudQuad.position(6); GLES20.glVertexAttribPointer(aKind, 1, GLES20.GL_FLOAT, false, stride, hudQuad);
        GLES20.glDisable(GLES20.GL_DEPTH_TEST);
        GLES20.glDisable(GLES20.GL_CULL_FACE);
        GLES20.glUniformMatrix4fv(uMvp, 1, false, o2, 0);
        GLES20.glActiveTexture(GLES20.GL_TEXTURE0); GLES20.glBindTexture(GLES20.GL_TEXTURE_2D, tex);
        GLES20.glUniform1i(uTex, 0);
        GLES20.glUniform1i(uMode, 2);
        GLES20.glDrawArrays(GLES20.GL_TRIANGLES, 0, 6);
    }
}
