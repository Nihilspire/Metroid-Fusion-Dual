package com.jack.fusiondual;

import android.opengl.GLES20;
import android.opengl.GLES30;
import android.opengl.GLES31;
import android.util.Log;

import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.FloatBuffer;
import java.util.HashMap;

/**
 * The 3D view's effects (0.23), each a switch in SETTINGS > PICTURE > 3D VIEW > EFFECTS. With all of them off Renderer3D draws as 0.22 did and
 * nothing here runs. The look was settled in mockups first (Metroid Fusion\3D additions mockups 2026-12-23); the numbers are theirs.
 *  - light: what's bright and strongly coloured (acid, shots, lamps) lights the room round it, and glows.
 *  - liquid: water, lava and acid get a top that mirrors the room; under the surface the picture wavers and gets murkier with depth.
 *  - shadow: Samus, enemies and BG1 on the floor, the side faces, BG2 and BG3; darker corners.
 *  - air: vapour over lava and acid, and a little dust.
 *  - clean: the art's pixels keep an even size, and 4x multisampling for the edges.
 *
 * How: the room is drawn straight on into two small maps round the camera, what gives light and what stands in the way, and blurred. The scene's
 * shaders look into those by room position. A pixel's alpha says how much it glows, all the way through: see-through layers blend with GL's
 * constant alpha instead of their own. The order of drawing is Renderer3D.onDrawFrame's; a change there belongs here too. One difference: a BG3
 * with no clear pixel comes after the walls, so only what shows of it is worked out (far).
 *
 * The room is one pass from start to end (0.25). 0.24 copied the picture twice on the way for the liquids to bend, and each copy made a phone's chip
 * write out and read back every sample: a third of the time on the Pocket Duo's. So a liquid is blended over what's behind it, its top mirrors a
 * small straight-on picture of the room (mirror), and the wavering is done as the finished picture goes to the window (OUT WET).
 *
 * GLES 3 where there is one (multisampling needs it), GLES 2 with OES_standard_derivatives otherwise. If a shader or a buffer is refused, broken is
 * set and the view goes on as 0.22's. No Android code but GL and the log, so tests/scene3d/gles runs it on the desktop on a real GLES.
 *
 * 2D has them too (0.26, flat at the end): the game's own finished picture, wide or not, and over it the same light, shadows and liquids from the same
 * two maps. What each of its pixels is (fusionwide.c's class) says how: BG2 takes the shadows, BG1 doesn't, and the energy and messages are left alone.
 */
final class Fx3D {
    volatile boolean light, liquid, shadow, air, clean;
    /** This device's driver refused something: the plain view, and why (the log, SHOW FPS). */
    boolean broken;
    /** For the tests: the clock in seconds (below 0: the real one). */
    float testTime = -1;
    /** For the tests: 2 as on a GLES 2 driver, 1 as on one without derivatives either. */
    int testGles = 3;

    private static final int MAP_W = 688, MAP_H = 512, GRID = 16, DUST = 347, DUST_W = 1100, DUST_H = 560, SAMPLES = 4;
    // The maps' smallest copies are 43 x 32, a sixteenth: the window moves in steps of that (GRID), so the light and shadows keep still as the view scrolls.
    /** Room pixels of art to have ready past the view (Scene3D.pad): how far a shadow or a light reaches in. */
    static final int PAD = 96;
    /** How much of the murk under the surface: none, water, lava, lava, acid. The more, the less of what's down there shows. */
    private static final float[] MURK = { 0, 0.12f, 0.28f, 0.28f, 0.72f };

    boolean any() { return light || liquid || shadow || air || clean; }
    boolean maps() { return light || liquid || shadow || air; }

    // ------------------------------------------------------------------ shaders
    private static final String VS =
        "attribute vec3 aPos; attribute vec2 aUv; attribute float aShade; attribute float aKind;\n" +
        "uniform mat4 uMvp; varying vec2 vUv; varying float vShade; varying float vKind; varying vec3 vPos;\n" +
        "void main(){ vUv = aUv; vShade = aShade; vKind = aKind; vPos = aPos; gl_Position = uMvp * vec4(aPos, 1.0); }";

    private static final String COMMON =
        "varying vec2 vUv; varying float vShade; varying float vKind; varying vec3 vPos;\n" +
        "uniform sampler2D uTex; uniform sampler2D uPal; uniform sampler2D uMask;\n" +
        "vec4 palAt(vec2 uv){ float i = floor(texture2D(uTex, uv).r * 255.0 + 0.5); return texture2D(uPal, vec2((i + 0.5) / 256.0, 0.5)); }\n" +
        "bool bg1(){ float m = floor(texture2D(uMask, vec2(vPos.x, -vPos.y) / 1024.0).r * 255.0 + 0.5); return mod(m, 16.0) > 0.5; }\n" +
        "float luma(vec3 c){ return dot(c, vec3(0.30, 0.59, 0.11)); }\n" +
        // bright and strongly coloured: lamps, bolts, shots. White metal and dull paint give 0.
        "float glowOf(vec3 c){ float a = max(c.r, max(c.g, c.b)), b = min(c.r, min(c.g, c.b)); return smoothstep(0.72, 0.97, a) * smoothstep(0.45, 0.85, (a - b) / max(a, 0.01)); }\n" +
        "float hash(vec2 p){ vec3 q = fract(vec3(p.xyx) * 0.1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }\n" +
        "float noise(vec2 p){ vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f);\n" +
        "  return mix(mix(hash(i), hash(i + vec2(1.0, 0.0)), f.x), mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), f.x), f.y); }\n";

    /** The room straight on: what gives light, or (OCC) what stands in its way. */
    private static final String FS_MAP = COMMON +
        "uniform float uEmit, uSurf, uPaint;\n" +
        "void main(){\n" +
        "#ifdef SPRITE\n" +
        "  vec4 p = texture2D(uTex, vUv); if (p.a < 0.5) discard; if (vKind > 4.5 && bg1()) discard;\n" +
        "  bool shot = vKind > 2.5 && vKind < 3.5; float e = shot ? 1.0 : 0.30 * glowOf(p.rgb);\n" +
        "#ifdef OCC\n" +
        "  if (shot) discard;\n" +
        "#endif\n" +
        "#else\n" +
        "  vec4 p = palAt(vUv); if (p.a < 0.5) discard;\n" +
        "  float e = uEmit < 0.0 || vPos.y > uSurf + 5.0 ? glowOf(p.rgb) * uPaint : uEmit;\n" +      // acid and lava shine all through; what's above their surface as anything else
        "#endif\n" +
        "#if defined(OCC)\n" +
        "  FRAG = vec4(1.0);\n" +
        "#elif defined(PLAIN)\n" +
        "  FRAG = vec4(p.rgb, 1.0);\n" +
        "#else\n" +
        "  FRAG = vec4(p.rgb * e, 1.0);\n" +
        "#endif\n" +
        "}";

    // One of: FAR, MID, MAIN (the terrain), SPRITE, BLEND (any see-through layer), PANE (a liquid's front), TOP (its surface), SKY.
    // With: LIGHT, SHADOW, CLEAN, SAMPLES (each of a pixel's samples is kept or cut on its own).
    private static final String FS = COMMON +
        "uniform vec4 uFade, uKeep; uniform vec2 uBlend; uniform vec3 uLight; uniform float uLightOn, uPaint;\n" +
        "float faded(vec2 p){ return p.x > uKeep.x && p.x < uKeep.z && p.y > uKeep.y && p.y < uKeep.w ? 0.0 : uFade.a; }\n" +
        "uniform sampler2D uLmap, uOcc, uOccW, uScn;\n" +
        "uniform vec4 uWin; uniform vec3 uEye, uDeep; uniform float uTime, uSurf, uFloorY, uBody, uLiqGlow, uMurk; uniform vec2 uTexSize;\n" +
        "const vec3 K = vec3(-0.225, 0.37, 0.90);\n" +                                     // toward the key light
        "vec2 win(vec2 p){ return (p - uWin.xy) * uWin.zw; }\n" +
        "float lamp(vec2 p){ return uLightOn > 0.5 ? mix(1.15, 0.3, smoothstep(24.0, 160.0, distance(p, uLight.xy) / uLight.z)) : 1.0; }\n" +
        "vec3 dim(vec3 c){\n" +                                                          // LIGHT ON SAMUS and the game's fades, as Renderer3D's fx
        "  if (uLightOn > 0.5) c *= mix(1.15, 0.3, smoothstep(24.0, 160.0, distance(vPos.xy, uLight.xy) / uLight.z));\n" +
        "  return mix(c, uFade.rgb, faded(vPos.xy)); }\n" +
        "float sunk(float y){ return 1.0 - 0.8 * uLiqGlow * smoothstep(30.0, 100.0, uSurf - y); }\n" +      // far under lava or acid, its light doesn't wash everything out
        "vec3 lightMap(vec2 q){ vec3 l = texture2D(uLmap, q).rgb; float a = luma(l); return max(mix(vec3(a), l, 1.35), 0.0); }\n" +
        "#ifdef SPRITE\n" +
        "#define FETCH(q) texture2D(uTex, q)\n" +
        "#else\n" +
        "#define FETCH(q) palAt(q)\n" +
        "#endif\n" +
        "#ifdef SAMPLES\n" +
        "uniform vec4 uSmpX, uSmpY; vec4 keep;\n" +                                      // where the GPU's samples lie, from the pixel's middle
        "#endif\n" +
        "#ifdef CLEAN\n" +
        // The four pixels of art round the point, blended only across the width of one screen pixel. Clear ones count as nothing.
        "vec4 art(vec2 uv){\n" +
        "  vec2 s = uv * uTexSize, t = s - 0.5, w = clamp(fwidth(s), 0.001, 1.0), b = floor(t), f = clamp((t - b - 0.5) / w + 0.5, 0.0, 1.0), I = 1.0 / uTexSize, o = (b + 0.5) * I;\n" +
        "  vec4 a = FETCH(o), c = FETCH(o + vec2(I.x, 0.0)), d = FETCH(o + vec2(0.0, I.y)), e = FETCH(o + I);\n" +
        "#ifdef SAMPLES\n" +
        // Each sample by the pixel of art it falls on. Coverage from the blended alpha would thin every cut-out's edge, and let the wall behind
        // show in a hairline where a front meets its side face.
        "  vec4 sx = step(0.5, t.x - b.x + dFdx(s.x) * uSmpX + dFdy(s.x) * uSmpY), sy = step(0.5, t.y - b.y + dFdx(s.y) * uSmpX + dFdy(s.y) * uSmpY);\n" +
        "  keep = mix(mix(vec4(a.a), vec4(c.a), sx), mix(vec4(d.a), vec4(e.a), sx), sy);\n" +
        "#endif\n" +
        "  a.rgb *= a.a; c.rgb *= c.a; d.rgb *= d.a; e.rgb *= e.a;\n" +
        "  vec4 r = mix(mix(a, c, f.x), mix(d, e, f.x), f.y); vec4 q = r.a < 0.02 ? a + c + d + e : r;\n" +
        "  return vec4(q.rgb / max(q.a, 0.001), r.a);\n" +
        "}\n" +
        "#else\n" +
        "#define art(uv) FETCH(uv)\n" +
        "#endif\n" +
        "#ifdef SOLID\n" +
        "#define WHOLE\n" +
        "#define CUT(p) { }\n" +
        "#elif defined(SAMPLES)\n" +
        "#define WHOLE gl_SampleMask[0] = 15;\n" +
        "#define CUT(p) { if (keep.x + keep.y + keep.z + keep.w < 0.5) discard; gl_SampleMask[0] = (keep.x > 0.5 ? 1 : 0) + (keep.y > 0.5 ? 2 : 0) + (keep.z > 0.5 ? 4 : 0) + (keep.w > 0.5 ? 8 : 0); }\n" +
        "#else\n" +
        "#define WHOLE\n" +
        "#define CUT(p) { if (p.a < 0.5) discard; }\n" +
        "#endif\n" +
        // SHADOWS: from the point toward the key light, through the depth BG1 fills and the plane the sprites stand on. On BG3, far back, softer.
        "#ifdef SHADOW\n" +
        "#ifdef FAR\n" +
        "float figs(vec2 q){ return mix(texture2D(uOcc, q).g, texture2D(uOccW, q).g, 0.72); }\n" +
        "float walls(vec2 q){ return mix(texture2D(uOcc, q).r, texture2D(uOccW, q).r, 0.8); }\n" +
        "#else\n" +
        "float figs(vec2 q){ return texture2D(uOcc, q).g; }\n" +
        "float walls(vec2 q){ return texture2D(uOcc, q).r; }\n" +
        "#endif\n" +
        "float shadowAt(vec3 P, vec3 N){\n" +
        "#ifdef FAR\n" +
        "  float s = 0.0; vec2 k = K.xy / K.z * 0.92;\n" +
        "#else\n" +
        "  float s = 0.0; vec2 k = K.xy / K.z;\n" +
        "#endif\n" +
        "  float t = 13.0 - P.z;\n" +
        "  if (t > 0.4) s = smoothstep(0.1, 0.8, figs(win(P.xy + k * t)));\n" +
        "  if (P.z < 12.0) {\n" +
        "    float m = 0.0, z0 = max(P.z + 1.5, -15.0);\n" +
        "    for (int i = 0; i < 6; i++) { float z = mix(z0, 14.0, float(i) / 5.0); m = max(m, walls(win(P.xy + N.xy * 1.5 + k * (z - P.z)))); }\n" +
        "    m = smoothstep(0.25, 0.95, m);\n" +
        "#ifdef FAR\n" +
        "    m *= 0.28;\n" +
        "#endif\n" +
        "    s = max(s, m);\n" +
        "  }\n" +
        "  return s;\n" +
        "}\n" +
        "#endif\n" +
        "float ripple(vec2 p){ return sin(p.x * 0.21 + uTime * 1.7) + 0.7 * sin(p.x * 0.093 - p.y * 0.31 - uTime * 1.1) + 0.6 * sin(p.y * 0.42 + p.x * 0.05 + uTime * 2.3); }\n" +
        "void main(){\n" +
        "  WHOLE\n" +
        "#if defined(SKY)\n" +
        "  FRAG = vec4(texture2D(uTex, vUv).rgb, 0.0);\n" +
        "#elif defined(TOP)\n" +
        "  vec3 P = vPos, V = normalize(P - uEye);\n" +
        "  float e = 1.6, r0 = ripple(P.xz), rx = ripple(P.xz + vec2(e, 0.0)) - r0, rz = ripple(P.xz + vec2(0.0, e)) - r0;\n" +
        "  vec3 N = normalize(vec3(-rx * 0.16, 1.0, -rz * 0.16)), R = reflect(V, N); R.z = min(R.z, -0.05);\n" +
        "  float fr = 0.18 + 0.72 * pow(1.0 - max(dot(-V, N), 0.0), 3.0), line = smoothstep(1.35, 2.0, r0), back = smoothstep(-33.0, -27.0, P.z);\n" +
        "#ifdef GLOW\n" +
        "  FRAG = vec4((0.22 + 0.4 * line) * back);\n" +
        "#else\n" +
        "  vec3 hit = P + R * ((-9.0 - P.z) / R.z);\n" +                                 // what it mirrors: BG1 where there's some, or the wall behind
        "  if (P.z < -8.0 || texture2D(uOcc, win(hit.xy)).r < 0.5) hit = P + R * ((-40.0 - P.z) / R.z);\n" +
        "  vec3 refl = texture2D(uScn, win(hit.xy)).rgb * lamp(hit.xy) * 0.85;\n" +
        "  vec3 deep = uDeep, H = normalize(K - V), col = mix(deep * 1.15, refl * 1.1 + deep * 0.35, fr) + vec3(0.9) * pow(max(dot(N, H), 0.0), 90.0) * 0.7 + (deep + 0.12) * line * 0.5;\n" +
        "  float under = 0.45 * (1.0 - fr), k = 0.93 * back;\n" +                          // how much of what's below comes through
        "#ifdef SHADOW\n" +
        "  float sh = 1.0 - 0.35 * shadowAt(P, N); col *= sh; under *= sh;\n" +
        "#endif\n" +
        "  FRAG = vec4(k * dim(col), 1.0 - k + k * under * lamp(P.xy) * (1.0 - uFade.a));\n" +
        "#endif\n" +
        "#elif defined(SPRITE)\n" +
        "  vec4 c = art(vUv); CUT(c)\n" +
        "  if (vKind > 4.5 && bg1()) discard;\n" +
        "  bool shot = vKind > 2.5 && vKind < 3.5; vec3 base = c.rgb * vShade;\n" +
        "  float glow = shot ? smoothstep(0.35, 0.8, max(c.r, max(c.g, c.b))) : 0.45 * glowOf(c.rgb);\n" +
        "#ifdef LIGHT\n" +
        "  if (shot) base *= 1.12; else base += (c.rgb + 0.05) * lightMap(win(vPos.xy)) * sunk(vPos.y) * 0.48 * vShade * (1.0 - 0.7 * base);\n" +
        "#endif\n" +
        "  FRAG = vec4(dim(base), glow);\n" +
        "#elif defined(BLEND)\n" +
        "  vec4 p = art(vUv); CUT(p)\n" +
        "  if (vKind > 4.5 && bg1()) discard;\n" +
        "  FRAG = vec4(dim(p.rgb) * uBlend.x, 0.0);\n" +
        "#elif defined(PANE)\n" +                                                      // its colour, and how much of what's behind it comes through
        "  vec4 p = art(vUv); vec3 P = vPos; float dep = uSurf - P.y;\n" +               // how far under the surface
        "  if (uBody > 0.5) p = vec4(uDeep / max(uBlend.x, 0.2), 1.0); else { if (P.y < uFloorY) discard; CUT(p) }\n" +   // under the room: its plain body, not BG0 run on (which has the surface again)
        "#ifdef GLOW\n" +
        "  FRAG = dep < -5.0 ? vec4(0.0) : vec4(sunk(P.y) * (0.03 + 0.15 * smoothstep(9.0, 0.0, dep) + 0.5 * glowOf(p.rgb)));\n" +
        "#else\n" +
        "  if (dep < -5.0) { FRAG = vec4(dim(p.rgb) * uBlend.x, uBlend.y); return; }\n" +       // above it: see-through, as ever
        "  float n1 = noise(vec2(P.x * 0.115 + uTime * 0.5, P.y * 0.16 - uTime * 0.35)), n2 = noise(vec2(P.x * 0.13 - uTime * 0.42, P.y * 0.15 + uTime * 0.3) + 17.0);\n" +
        "  float thru = (1.0 - 0.28 * exp(-max(dep - 40.0 * uLiqGlow, 0.0) / 60.0) + pow(1.0 - abs(n1 - n2), 9.0) * 0.55 * exp(-dep / 34.0)) * uBlend.y;\n" +   // light rippling over what's down there
        "  float murk = (1.0 - exp(-dep / 70.0)) * uMurk; vec3 deep = dim(uDeep); thru *= 1.0 - murk;\n" +
        "  FRAG = vec4(dim(p.rgb) * uBlend.x * (1.0 - murk) + deep * ((0.72 + 0.5 * n1) * murk + smoothstep(12.0, 0.0, dep) * 0.35 + 0.8 * max(thru - 1.0, 0.0)), min(thru, 1.0));\n" +
        "#endif\n" +
        "#else\n" +                                                                      // FAR, MID, MAIN
        "  vec4 p = art(vUv); vec3 P = vPos; bool clear = false;\n" +
        "  if (vKind > 0.5) CUT(p) else if (p.a < 0.5) { clear = true; p.rgb = vec3(0.035, 0.035, 0.055); }\n" +
        "  vec3 base = p.rgb * vShade, N = vec3(0.0, 0.0, 1.0);\n" +
        "  float glow = clear ? 0.0 : glowOf(p.rgb) * uPaint * (vKind > 0.5 ? 1.0 : 0.25) * sunk(P.y);\n" +
        "#ifndef FAR\n" +
        "#if defined(LIGHT) || defined(SHADOW)\n" +
        "#ifdef SLOPES\n" +
        "  N = normalize(cross(dFdx(vPos), dFdy(vPos))); if (dot(N, uEye - P) < 0.0) N = -N;\n" +
        "  if (vKind > 0.5) N = normalize(mix(N, vec3(0.0, 0.0, 1.0), 0.35));\n" +
        "#else\n" +
        "  if (vKind < 0.5) N = vShade > 0.8 ? vec3(0.0, 1.0, 0.0) : vShade < 0.5 ? vec3(0.0, -1.0, 0.0) : vec3(uEye.x > P.x ? 1.0 : -1.0, 0.0, 0.0);\n" +     // the side faces' own shades
        "#endif\n" +
        "#endif\n" +
        "#endif\n" +
        "#ifdef SHADOW\n" +
        "  float sh = shadowAt(P, N); if (dot(N, K) < 0.05) sh = max(sh, 0.35);\n" +
        "#if defined(FAR)\n" +
        "  base *= 1.0 - 0.55 * sh;\n" +
        "#elif defined(MID)\n" +
        "  base *= (1.0 - 0.64 * sh) * (1.0 - 0.40 * texture2D(uOccW, win(P.xy)).r);\n" +
        "#else\n" +
        "  base *= (1.0 - 0.64 * sh) * (1.0 - (vKind < 0.5 ? 0.42 * smoothstep(9.0, -15.0, P.z) : 0.0));\n" +
        "#endif\n" +
        "#endif\n" +
        "#ifdef LIGHT\n" +
        "  vec3 l = lightMap(win(P.xy + N.xy * 5.0)) * sunk(P.y);\n" +
        "  vec2 gr = vec2(luma(texture2D(uLmap, win(P.xy + vec2(7.0, 0.0))).rgb) - luma(texture2D(uLmap, win(P.xy - vec2(7.0, 0.0))).rgb),\n" +
        "                 luma(texture2D(uLmap, win(P.xy + vec2(0.0, 7.0))).rgb) - luma(texture2D(uLmap, win(P.xy - vec2(0.0, 7.0))).rgb));\n" +     // where it comes from
        "  float nl = clamp(dot(N, normalize(vec3(gr / (luma(l) + 0.02) * 1.6, 0.55))) * 0.75 + 0.25, 0.0, 1.0), lm = max(l.r, max(l.g, l.b));\n" +
        "#if defined(FAR)\n" +
        "  float far = 0.62;\n" +
        "#elif defined(MID)\n" +
        "  float far = 0.95;\n" +
        "#else\n" +
        "  float far = 1.0;\n" +
        "#endif\n" +
        "  base *= mix(vec3(1.0), l / max(lm, 0.01), clamp(lm * nl, 0.0, 0.32) * smoothstep(0.2, 0.8, luma(base)));\n" +       // bright metal takes the colour rather than more light
        "  base += (p.rgb * (vKind > 0.5 ? 1.0 : 0.85) + 0.04) * l * nl * far * 1.9 * (1.0 - 0.78 * clamp(base, 0.0, 1.0));\n" +
        "#endif\n" +
        "  FRAG = vec4(dim(base), glow);\n" +
        "#endif\n" +
        "}";

    private static final String VS_QUAD = "attribute vec3 aPos; varying vec2 v; void main(){ v = aPos.xy * 0.5 + 0.5; gl_Position = vec4(aPos.xy, 0.0, 1.0); }";
    private static final String FS_BLUR = "varying vec2 v; uniform sampler2D uT; uniform vec2 uD;\n" +
        "void main(){ vec4 c = texture2D(uT, v) * 0.196; c += (texture2D(uT, v + uD * 1.41) + texture2D(uT, v - uD * 1.41)) * 0.2969;\n" +
        "  c += (texture2D(uT, v + uD * 3.29) + texture2D(uT, v - uD * 3.29)) * 0.0945; c += (texture2D(uT, v + uD * 5.18) + texture2D(uT, v - uD * 5.18)) * 0.0104; FRAG = c; }";
    private static final String FS_ADD = "varying vec2 v; uniform sampler2D uT, uB, uC; uniform vec3 uW; void main(){ FRAG = texture2D(uT, v) * uW.x + texture2D(uB, v) * uW.y + texture2D(uC, v) * uW.z; }";
    /** The room's light: at once when it comes, fading over a few frames when it goes. Quick shots made the whole room pulse. uWas: where the last one lay. */
    private static final String FS_LAMPS = "varying vec2 v; uniform sampler2D uT, uB, uC, uP; uniform vec3 uW; uniform vec4 uWas; uniform float uKeep;\n" +
        "void main(){ vec4 l = texture2D(uT, v) * uW.x + texture2D(uB, v) * uW.y + texture2D(uC, v) * uW.z; vec2 q = v * uWas.zw + uWas.xy;\n" +
        "  if (uKeep > 0.0 && q == clamp(q, 0.0, 1.0)) l = max(l, mix(l, texture2D(uP, q), uKeep) - 0.004); FRAG = l; }";
    private static final String FS_BRIGHT = "varying vec2 v; uniform sampler2D uT; uniform vec2 uD;\n" +
        "void main(){ vec3 s = vec3(0.0); for (int j = 0; j < 4; j++) for (int i = 0; i < 4; i++) { vec4 c = texture2D(uT, v + (vec2(float(i), float(j)) - 1.5) * uD); s += c.rgb * c.a; } FRAG = vec4(s / 16.0, 1.0); }";
    private static final String FS_OUT = "varying vec2 v; uniform sampler2D uT;\n" +
        "#ifdef WET\n" +
        "uniform vec3 uX, uY, uZ; uniform float uSurf, uTime; uniform vec2 uScr;\n" +       // from the screen back to the liquid's front, a plane
        "#endif\n" +
        "#ifdef LIGHT\n" +
        "uniform sampler2D uB;\n" +
        "#endif\n" +
        "void main(){ vec2 q = v;\n" +
        "#ifdef WET\n" +                                                                 // what's under the surface wavers
        "  vec3 n = vec3(v * 2.0 - 1.0, 1.0); vec2 P = vec2(dot(uX, n), dot(uY, n)) / dot(uZ, n); float dep = uSurf - P.y;\n" +
        "  if (dep > 0.0) q = clamp(v + vec2(sin(P.y * 0.33 + uTime * 2.6) + 0.6 * sin(P.y * 0.71 - uTime * 1.9 + P.x * 0.05), 0.7 * sin(P.x * 0.19 + uTime * 2.1))\n" +
        "    * smoothstep(0.0, 14.0, dep) * mix(0.62, 0.25, smoothstep(40.0, 160.0, dep)) / 240.0 * uScr, 0.002, 0.998);\n" +
        "#endif\n" +
        "  vec3 c = texture2D(uT, q).rgb;\n" +
        "#ifdef LIGHT\n" +
        "  c += texture2D(uB, q).rgb * (1.0 - 0.6 * c);\n" +
        "#endif\n" +
        "  FRAG = vec4(c, 1.0); }";
    // AIR. The dust is a block of specks that repeats, so there's always some round the camera: a speck wraps out of sight.
    private static final String AIR_DIM = "uniform vec3 uLight; uniform float uLightOn, uFadeA; varying vec3 vPos;\n" +
        "float shown(){ return (1.0 - uFadeA) * (uLightOn > 0.5 ? mix(1.15, 0.3, smoothstep(24.0, 160.0, distance(vPos.xy, uLight.xy) / uLight.z)) : 1.0); }\n";
    private static final String VS_DUST = "attribute vec4 aPos; uniform mat4 uMvp; uniform float uTime, uPx; uniform vec2 uC; varying vec3 vPos; varying float vA;\n" +
        "void main(){ vec2 S = vec2(" + DUST_W + ".0, " + DUST_H + ".0); vec3 p = vec3(uC + mod(aPos.xy - uC, S) - S * 0.5, aPos.z);\n" +
        "  p.x += sin(uTime * 0.35 + aPos.w * 40.0) * 7.0; p.y += cos(uTime * 0.27 + aPos.w * 71.0) * 5.0; vPos = p; vA = 0.35 + 0.65 * fract(aPos.w * 13.7);\n" +
        "  gl_Position = uMvp * vec4(p, 1.0); gl_PointSize = uPx * (0.7 + 1.5 * fract(aPos.w * 7.3)); }";
    private static final String FS_DUST = "varying float vA; uniform sampler2D uLmap; uniform vec4 uWin; uniform vec3 uHaze;\n" +
        "void main(){\n" +
        "#ifdef FLAT\n" +
        "  if (hidden()) discard;\n" +
        "#endif\n" +
        "  float a = smoothstep(1.0, 0.1, length(gl_PointCoord - 0.5) * 2.0) * vA * shown(); vec3 l = texture2D(uLmap, (vPos.xy - uWin.xy) * uWin.zw).rgb;\n" +
        "  FRAG = vec4((l * 1.3 + uHaze * 0.9 + 0.07) * a, 1.0); }";
    private static final String FS_VAPOUR = AIR_DIM + "uniform float uTime, uSurf; uniform vec3 uDeep;\n" +
        "float hash(vec2 p){ vec3 q = fract(vec3(p.xyx) * 0.1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }\n" +
        "float noise(vec2 p){ vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f);\n" +
        "  return mix(mix(hash(i), hash(i + vec2(1.0, 0.0)), f.x), mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), f.x), f.y); }\n" +
        "void main(){ float h = vPos.y - uSurf; vec2 q = vec2(vPos.x * 0.045 + vPos.z * 0.7, vPos.y * 0.06 - uTime * 0.55);\n" +
        "  float n = noise(q) * 0.55 + noise(q * 2.1 + 3.7) * 0.3 + noise(q * 4.3 + 9.1) * 0.15;\n" +
        "  float a = smoothstep(0.38, 0.85, n) * smoothstep(38.0, 4.0, h) * smoothstep(-1.0, 3.0, h) * shown();\n" +
        "  FRAG = vec4((uDeep * 0.9 + 0.06) * a * 0.62, 1.0); }";

    // ------------------------------------------------------------------ 2D's shaders (0.26)
    /** The 2D picture with the effects on it, at a few times its size: its colours, and in the alpha how much each glows, as in FS. The numbers are FS's
     *  for a wall seen straight on; what stands where is told by the class of each pixel instead of the depth. */
    private static final String FS_FLAT =
        "varying vec2 v; uniform sampler2D uT, uC, uLmap, uOcc, uOccW, uScn, uEmitted;\n" +
        "uniform vec4 uWin, uAt; uniform vec2 uTexK; uniform vec3 uDeep, uVeil, uPaints; uniform float uTime, uSurf, uLiqGlow, uMurk, uAmt, uFadeA;\n" +
        "float luma(vec3 c){ return dot(c, vec3(0.30, 0.59, 0.11)); }\n" +
        "float glowOf(vec3 c){ float a = max(c.r, max(c.g, c.b)), b = min(c.r, min(c.g, c.b)); return smoothstep(0.72, 0.97, a) * smoothstep(0.45, 0.85, (a - b) / max(a, 0.01)); }\n" +
        "float hash(vec2 p){ vec3 q = fract(vec3(p.xyx) * 0.1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }\n" +
        "float noise(vec2 p){ vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f);\n" +
        "  return mix(mix(hash(i), hash(i + vec2(1.0, 0.0)), f.x), mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), f.x), f.y); }\n" +
        "vec2 win(vec2 p){ return (p - uWin.xy) * uWin.zw; }\n" +
        "float sunk(float y){ return 1.0 - 0.8 * uLiqGlow * smoothstep(30.0, 100.0, uSurf - y); }\n" +
        "vec3 lightMap(vec2 q){ vec3 l = texture2D(uLmap, q).rgb; float a = luma(l); return max(mix(vec3(a), l, 1.35), 0.0) * (1.0 - uFadeA); }\n" +
        "void main(){\n" +
        "  vec2 tc = vec2(v.x, 1.0 - v.y) * uTexK; vec3 C = texture2D(uT, tc).rgb; float k = floor(texture2D(uC, tc).r * 255.0 + 0.5);\n" +
        "  if (k > 254.5) { FRAG = vec4(C, 0.0); return; }\n" +                          // the energy, the map, a message
        "  float top = mod(k, 8.0), under = mod(floor(k / 8.0), 8.0); bool see = top < 0.5 && under < 6.5; float lay = see ? under : top;\n" +
        "  vec2 P = uAt.xy + vec2(v.x, v.y - 1.0) * uAt.zw, q = win(P); float dep = uSurf - P.y, glow = 0.0;\n" +
        "#ifdef LIQUID\n" +
        "  bool sub = top < 0.5 && dep > -5.0;\n" +
        "#else\n" +
        "  bool sub = false;\n" +
        "#endif\n" +
        "  vec3 back = sub ? max(C - uDeep, 0.0) : see ? max(C - uVeil, 0.0) : C, body = C - back, c = back;\n" +      // what's behind a liquid or a veil (fog, the alarm's red), as much as its colour doesn't account for
        "  bool fig = lay > 3.5 && lay < 4.5, wall = lay > 0.5 && lay < 1.5, mid = lay > 1.5 && lay < 2.5, far = lay > 2.5 && lay < 3.5;\n" +
        "#ifdef SHADOW\n" +
        "  if (mid || far) {\n" +
        "    vec2 s = vec2(-0.25, 0.4111) * (far ? 0.92 : 1.0); float z = far ? -70.0 : -19.0, m = 0.0; vec2 o = win(P + s * (13.0 - z));\n" +
        "    float g = texture2D(uOcc, o).g; if (far) g = mix(g, texture2D(uOccW, o).g, 0.72); g = smoothstep(0.1, 0.8, g);\n" +
        "    for (int i = 0; i < 6; i++) { vec2 e = win(P + s * (mix(-15.0, 14.0, float(i) / 5.0) - z)); float w = texture2D(uOcc, e).r; if (far) w = mix(w, texture2D(uOccW, e).r, 0.8); m = max(m, w); }\n" +
        "    m = smoothstep(0.25, 0.95, m) * (far ? 0.28 : 1.0); g = max(g, m);\n" +
        "    c *= far ? 1.0 - 0.55 * g : (1.0 - 0.50 * g) * (1.0 - 0.28 * texture2D(uOccW, q).r);\n" +      // lighter than FS's: with no depth to see, a pipe's shadow looked like a burn
        "  }\n" +
        "#endif\n" +
        "#ifdef LIGHT\n" +
        "  bool shot = fig && luma(texture2D(uEmitted, q).rgb) > 0.5 * luma(C) && luma(C) > 0.1;\n" +       // a shot is on the light map at full strength, anything else at under a third
        "  vec3 l = lightMap(q) * sunk(P.y);\n" +
        "  if (shot) c *= 1.12; else if (fig) c += (back + 0.05) * l * 0.48 * (1.0 - 0.7 * c);\n" +
        "  else if (wall || mid || far) {\n" +
        "    vec2 gr = vec2(luma(texture2D(uLmap, win(P + vec2(7.0, 0.0))).rgb) - luma(texture2D(uLmap, win(P - vec2(7.0, 0.0))).rgb),\n" +
        "                   luma(texture2D(uLmap, win(P + vec2(0.0, 7.0))).rgb) - luma(texture2D(uLmap, win(P - vec2(0.0, 7.0))).rgb));\n" +
        "    float nl = normalize(vec3(gr / (luma(l) + 0.02) * 1.6, 0.55)).z * 0.75 + 0.25, lm = max(l.r, max(l.g, l.b));\n" +
        "    c *= mix(vec3(1.0), l / max(lm, 0.01), clamp(lm * nl, 0.0, 0.32) * smoothstep(0.2, 0.8, luma(c)));\n" +
        "    c += (back + 0.04) * l * nl * (far ? 0.62 : mid ? 0.95 : 1.0) * 1.9 * (1.0 - 0.78 * clamp(c, 0.0, 1.0));\n" +
        "  }\n" +
        "  if (shot) glow = smoothstep(0.35, 0.8, max(C.r, max(C.g, C.b))); else if (fig) glow = 0.45 * glowOf(C);\n" +
        "  else if (wall || mid || far) glow = glowOf(C) * (wall ? uPaints.z : mid ? uPaints.y : uPaints.x) * sunk(P.y);\n" +
        "#endif\n" +
        "  c += body;\n" +
        "#ifdef LIQUID\n" +
        "  if (sub) {\n" +
        "    float d = max(dep, 0.0), n1 = noise(vec2(P.x * 0.115 + uTime * 0.5, P.y * 0.16 - uTime * 0.35)), n2 = noise(vec2(P.x * 0.13 - uTime * 0.42, P.y * 0.15 + uTime * 0.3) + 17.0);\n" +
        "    float thru = 1.0 - 0.28 * exp(-max(d - 40.0 * uLiqGlow, 0.0) / 60.0) + pow(1.0 - abs(n1 - n2), 9.0) * 0.55 * exp(-d / 34.0), murk = (1.0 - exp(-d / 70.0)) * uMurk;\n" +
        "    vec3 deep = uDeep * (1.0 - uFadeA); thru *= 1.0 - murk;\n" +
        "    vec3 w = (c - back) + back * min(thru, 1.0) - body * murk + deep * ((0.72 + 0.5 * n1) * murk + smoothstep(12.0, 0.0, d) * 0.35 + 0.8 * max(thru - 1.0, 0.0));\n" +
        "    float r = sin(P.x * 0.21 + uTime * 1.7) + 0.7 * sin(P.x * 0.093 - dep * 0.62 - uTime * 1.1) + 0.6 * sin(dep * 0.84 + P.x * 0.05 + uTime * 2.3);\n" +   // near the top it mirrors the room, a little squashed
        "    vec3 refl = texture2D(uScn, win(vec2(P.x + r * 1.6, uSurf + 2.0 + d * 1.9 + r))).rgb * (1.0 - uFadeA);\n" +
        "    w = mix(w, refl * 0.9 + deep * 0.35, (0.34 - 0.16 * uLiqGlow) * smoothstep(20.0, 0.0, d) * smoothstep(-1.0, 1.5, dep));\n" +
        "    w += (deep + 0.12) * smoothstep(1.35, 2.0, r) * smoothstep(9.0, 0.0, d) * smoothstep(-1.0, 1.0, dep) * 0.30;\n" +
        "    c = w; glow = uLiqGlow > 0.5 ? sunk(P.y) * (0.03 + 0.15 * smoothstep(9.0, 0.0, dep) + 0.5 * glowOf(C)) : 0.0;\n" +
        "  }\n" +
        "#endif\n" +
        "#ifdef AIR\n" +
        "  float h = P.y - uSurf;\n" +
        "  if (uLiqGlow > 0.5 && h > -1.0 && h < 38.0) {\n" +                             // vapour, as VAPOUR: four sheets in the room, one before it all
        "    float a = 0.0; int n = fig || wall ? 1 : 5;\n" +
        "    for (int i = 0; i < 5; i++) { if (i >= n) break; float z = 17.0 - 11.0 * float(i); vec2 s = vec2(P.x * 0.045 + z * 0.7, P.y * 0.06 - uTime * 0.55);\n" +
        "      a += smoothstep(0.38, 0.85, noise(s) * 0.55 + noise(s * 2.1 + 3.7) * 0.3 + noise(s * 4.3 + 9.1) * 0.15); }\n" +
        "    c += (uDeep * 0.9 + 0.06) * a * smoothstep(38.0, 4.0, h) * smoothstep(-1.0, 3.0, h) * 0.62 * (1.0 - uFadeA);\n" +
        "  }\n" +
        "#endif\n" +
        "  FRAG = vec4(mix(C, c, uAmt), glow * uAmt);\n" +
        "}";
    /** And to the window: its pixels even in size (CLEAN: blended only across one screen pixel, where they meet), what's under water wavering, the glow. */
    private static final String FS_LAST =
        "varying vec2 v; uniform sampler2D uT, uC, uB; uniform vec4 uAt, uMap; uniform vec3 uArt; uniform vec2 uStep; uniform float uSurf, uTime, uWet, uGlow;\n" +
        "vec3 at(vec2 s){ return texture2D(uT, s / uArt.xy * uMap.xy + uMap.zw).rgb; }\n" +
        "bool hud(vec2 s){ return texture2D(uC, vec2(s.x, uArt.y - s.y) / vec2(512.0, 256.0)).r > 0.998; }\n" +
        "void main(){ vec2 s = v * uArt.xy; bool still = uWet + uGlow < 0.001 || hud(s);\n" +
        "  float dep = uSurf - (uAt.y - uArt.y + s.y), x = uAt.x + s.x, y = uAt.y - uArt.y + s.y;\n" +
        "  if (!still && dep > 0.0) {\n" +
        "    vec2 o = s + vec2(sin(y * 0.33 + uTime * 2.6) + 0.6 * sin(y * 0.71 - uTime * 1.9 + x * 0.05), 0.7 * sin(x * 0.19 + uTime * 2.1)) * smoothstep(0.0, 14.0, dep) * mix(0.62, 0.25, smoothstep(40.0, 160.0, dep)) * uWet;\n" +
        "    o = clamp(o, vec2(0.5), uArt.xy - 0.5); if (!hud(o)) s = o; }\n" +
        "#ifdef CLEAN\n" +
        "  vec2 e = floor(s + 0.5), f = clamp((s - e) / uStep + 0.5, 0.0, 1.0), a = max(min(s, e - uArt.z), vec2(uArt.z)), b = min(max(s, e + uArt.z), uArt.xy - uArt.z);\n" +      // e: the corner where the nearest four meet
        "  vec3 c = mix(mix(at(a), at(vec2(b.x, a.y)), f.x), mix(at(vec2(a.x, b.y)), at(b), f.x), f.y);\n" +
        "#else\n" +
        "  vec3 c = at(s);\n" +
        "#endif\n" +
        "  if (!still) c += texture2D(uB, s / uArt.xy).rgb * (1.0 - 0.6 * c) * uGlow;\n" +
        "  FRAG = vec4(c, 1.0); }";
    /** A speck in 2D: behind what it's behind, by what the pixel there is. */
    private static final String FLAT_DUST = "uniform sampler2D uCls; uniform vec4 uScr;\n" +
        "bool hidden(){ float k = floor(texture2D(uCls, vec2(gl_FragCoord.x * uScr.x, uScr.w - gl_FragCoord.y * uScr.y)).r * 255.0 + 0.5), t = mod(k, 8.0);\n" +
        "  return k > 254.5 || (t < 1.5 || t > 3.5 && t < 4.5) && vPos.z < 15.0 || t > 1.5 && t < 2.5 && vPos.z < -19.0; }\n";

    // ------------------------------------------------------------------ GL
    private static final class Prog {
        int id; final HashMap<String, Integer> loc = new HashMap<String, Integer>();
        int u(String n) { Integer l = loc.get(n); if (l == null) { l = GLES20.glGetUniformLocation(id, n); loc.put(n, l); } return l; }
        void f(String n, float x) { GLES20.glUniform1f(u(n), x); }
        void f(String n, float x, float y) { GLES20.glUniform2f(u(n), x, y); }
        void f(String n, float x, float y, float z) { GLES20.glUniform3f(u(n), x, y, z); }
        void f(String n, float x, float y, float z, float w) { GLES20.glUniform4f(u(n), x, y, z, w); }
        void i(String n, int x) { GLES20.glUniform1i(u(n), x); }
        void m(String n, float[] m) { GLES20.glUniformMatrix4fv(u(n), 1, false, m, 0); }
    }
    private static final class Target { int tex, fbo, w, h; }

    private boolean es3, slopes, depth24;
    private int maskShader;                                              // the GLSL version whose gl_SampleMask this driver has: 300 (by extension), 320, 0 none
    private String gl = "";
    private final HashMap<String, Prog> progs = new HashMap<String, Prog>();
    private final HashMap<String, Target> targets = new HashMap<String, Target>();
    private int vboQuad, vboMap, vboDust, vboLiq;
    private int sceneW, sceneH, sceneTex, sceneFbo, sceneDepth, msFbo, msColor, msDepth;
    private final float[] smpX = { -0.125f, 0.375f, -0.375f, 0.125f }, smpY = { -0.375f, -0.125f, 0.125f, 0.375f };   // the usual places; asked for where GLES 3.1 can say
    private final FloatBuffer small = ByteBuffer.allocateDirect(1 << 17).order(ByteOrder.nativeOrder()).asFloatBuffer();
    private long lastNs; private float time;

    /** A new GL context: nothing made before is there any more. */
    void created() {
        progs.clear(); targets.clear(); lampFrame = -9;
        sceneW = sceneH = sceneTex = sceneFbo = sceneDepth = msFbo = msColor = msDepth = flatPic = flatCls = 0;
        broken = false;
        String v = "" + GLES20.glGetString(GLES20.GL_VERSION), x = " " + GLES20.glGetString(GLES20.GL_EXTENSIONS) + " ";
        int major = 2, minor = 0;
        java.util.regex.Matcher m = java.util.regex.Pattern.compile("OpenGL ES (\\d)\\.(\\d)").matcher(v);
        if (m.find()) { major = m.group(1).charAt(0) - '0'; minor = m.group(2).charAt(0) - '0'; }
        if (testGles < 3) major = 2;
        es3 = major >= 3;
        slopes = es3 || testGles > 1 && x.contains("GL_OES_standard_derivatives ");
        depth24 = es3 || x.contains("GL_OES_depth24 ");
        maskShader = !es3 ? 0 : x.contains("GL_OES_sample_variables ") ? 300 : minor >= 2 ? 320 : 0;
        at31 = es3 && minor >= 1;
        gl = v;
        int[] b = new int[4];
        GLES20.glGenBuffers(4, b, 0);
        vboQuad = b[0]; vboMap = b[1]; vboDust = b[2]; vboLiq = b[3];
        n = 0;
        for (float[] c : new float[][] { { -1, -1 }, { 1, -1 }, { 1, 1 }, { -1, -1 }, { 1, 1 }, { -1, 1 } }) vert(c[0], c[1], 0, 0, 0, 1, 2);
        send(vboQuad, GLES20.GL_STATIC_DRAW);
        java.util.Random r = new java.util.Random(7);
        n = 0;
        for (int i = 0; i < DUST; i++) { put(r.nextFloat() * DUST_W); put(r.nextFloat() * DUST_H); put(-60 + r.nextFloat() * 105); put(r.nextFloat()); }
        send(vboDust, GLES20.GL_STATIC_DRAW);
    }
    private boolean at31;

    private float[] buf = new float[1 << 12]; private int n;
    private void put(float v) { if (n == buf.length) buf = java.util.Arrays.copyOf(buf, n * 2); buf[n++] = v; }
    private void vert(float x, float y, float z, float u, float v, float sh, float kind) { put(x); put(y); put(z); put(u); put(v); put(sh); put(kind); }
    private void send(int vbo, int use) {
        FloatBuffer f = n <= small.capacity() ? small : ByteBuffer.allocateDirect(n * 4).order(ByteOrder.nativeOrder()).asFloatBuffer();
        f.clear(); f.put(buf, 0, n); f.position(0);
        GLES20.glBindBuffer(GLES20.GL_ARRAY_BUFFER, vbo);
        GLES20.glBufferData(GLES20.GL_ARRAY_BUFFER, n * 4, f, use);
    }
    private void attribs(int vbo) {
        GLES20.glBindBuffer(GLES20.GL_ARRAY_BUFFER, vbo);
        for (int i = 0; i < 4; i++) GLES20.glEnableVertexAttribArray(i);
        GLES20.glVertexAttribPointer(0, 3, GLES20.GL_FLOAT, false, 28, 0);
        GLES20.glVertexAttribPointer(1, 2, GLES20.GL_FLOAT, false, 28, 12);
        GLES20.glVertexAttribPointer(2, 1, GLES20.GL_FLOAT, false, 28, 20);
        GLES20.glVertexAttribPointer(3, 1, GLES20.GL_FLOAT, false, 28, 24);
    }
    private static void bind(int unit, int tex) { GLES20.glActiveTexture(GLES20.GL_TEXTURE0 + unit); GLES20.glBindTexture(GLES20.GL_TEXTURE_2D, tex); }

    private Prog prog(String kind) {
        boolean scene = kind.startsWith("FAR") || kind.equals("MID") || kind.equals("MAIN") || kind.equals("SPRITE") || kind.equals("BLEND") || kind.startsWith("PANE") || kind.startsWith("TOP") || kind.equals("SKY");
        boolean samples = scene && smp > 0 && maskShader > 0 && !kind.equals("SKY") && !kind.startsWith("TOP") && !kind.equals("FAR SOLID");
        StringBuilder d = new StringBuilder();
        for (String k : kind.split(" ")) d.append("#define ").append(k).append('\n');
        if ((scene || kind.startsWith("OUT")) && light) d.append("#define LIGHT\n");
        if (scene && shadow) d.append("#define SHADOW\n");
        if (scene && clean && slopes) d.append("#define CLEAN\n");
        if (scene && slopes) d.append("#define SLOPES\n");
        if (samples && clean && slopes) d.append("#define SAMPLES\n"); else samples = false;
        boolean flat = kind.startsWith("FLAT");
        if (flat && light) d.append("#define LIGHT\n");
        if (flat && shadow) d.append("#define SHADOW\n");
        if (flat && liquid) d.append("#define LIQUID\n");
        if (flat && air) d.append("#define AIR\n");
        if (flat && clean) d.append("#define CLEAN\n");
        String key = d.toString();
        Prog p = progs.get(key);
        if (p != null) return p;
        String vs = scene || kind.startsWith("MAP") || kind.equals("VAPOUR") ? VS : kind.endsWith("DUST") ? VS_DUST : VS_QUAD;
        String fs = scene ? FS : kind.startsWith("MAP") ? FS_MAP : kind.endsWith("DUST") ? AIR_DIM + (flat ? FLAT_DUST : "") + FS_DUST : kind.equals("FLAT") ? FS_FLAT : flat ? FS_LAST : kind.equals("VAPOUR") ? FS_VAPOUR : kind.equals("BLUR") ? FS_BLUR
                  : kind.equals("ADD") ? FS_ADD : kind.equals("LAMPS") ? FS_LAMPS : kind.equals("BRIGHT") ? FS_BRIGHT : FS_OUT;
        p = new Prog();
        p.id = GLES20.glCreateProgram();
        String hv, hf;
        if (es3) {
            String ver = samples && maskShader == 320 ? "#version 320 es\n" : "#version 300 es\n";
            hv = ver + "#define attribute in\n#define varying out\n";
            hf = ver + (samples && maskShader == 300 ? "#extension GL_OES_sample_variables : require\n" : "") + "precision highp float;\n#define varying in\n#define texture2D texture\nlayout(location = 0) out vec4 fragOut;\n#define FRAG fragOut\n";      // location said: with gl_SampleMask written too, Adreno 722 (Pocket Duo) otherwise keeps the depth and loses the colour
        } else {
            hv = "";
            hf = (slopes ? "#extension GL_OES_standard_derivatives : enable\n" : "") + "precision highp float;\n#define FRAG gl_FragColor\n";
        }
        int v = shader(GLES20.GL_VERTEX_SHADER, hv + vs, kind), f = shader(GLES20.GL_FRAGMENT_SHADER, hf + key + fs, kind);
        GLES20.glAttachShader(p.id, v); GLES20.glAttachShader(p.id, f);
        GLES20.glBindAttribLocation(p.id, 0, "aPos"); GLES20.glBindAttribLocation(p.id, 1, "aUv");
        GLES20.glBindAttribLocation(p.id, 2, "aShade"); GLES20.glBindAttribLocation(p.id, 3, "aKind");
        GLES20.glLinkProgram(p.id);
        GLES20.glDeleteShader(v); GLES20.glDeleteShader(f);
        int[] ok = new int[1];
        GLES20.glGetProgramiv(p.id, GLES20.GL_LINK_STATUS, ok, 0);
        if (ok[0] == 0) fail(kind + " link: " + GLES20.glGetProgramInfoLog(p.id));
        progs.put(key, p);
        return p;
    }
    private int shader(int type, String src, String kind) {
        int s = GLES20.glCreateShader(type);
        GLES20.glShaderSource(s, src);
        GLES20.glCompileShader(s);
        int[] ok = new int[1];
        GLES20.glGetShaderiv(s, GLES20.GL_COMPILE_STATUS, ok, 0);
        if (ok[0] == 0) fail(kind + " shader: " + GLES20.glGetShaderInfoLog(s));
        return s;
    }
    private void fail(String why) {
        if (!broken) Log.e("FusionDual", "3D effects off, this driver refused them (" + gl + "): " + why);
        broken = true;
    }

    private static int newTexture(int w, int h, int filter) {
        int[] id = new int[1];
        GLES20.glGenTextures(1, id, 0);
        bind(7, id[0]);
        GLES20.glTexImage2D(GLES20.GL_TEXTURE_2D, 0, GLES20.GL_RGBA, w, h, 0, GLES20.GL_RGBA, GLES20.GL_UNSIGNED_BYTE, null);
        GLES20.glTexParameteri(GLES20.GL_TEXTURE_2D, GLES20.GL_TEXTURE_MIN_FILTER, filter);
        GLES20.glTexParameteri(GLES20.GL_TEXTURE_2D, GLES20.GL_TEXTURE_MAG_FILTER, filter);
        GLES20.glTexParameteri(GLES20.GL_TEXTURE_2D, GLES20.GL_TEXTURE_WRAP_S, GLES20.GL_CLAMP_TO_EDGE);
        GLES20.glTexParameteri(GLES20.GL_TEXTURE_2D, GLES20.GL_TEXTURE_WRAP_T, GLES20.GL_CLAMP_TO_EDGE);
        return id[0];
    }
    private static int newFbo(int tex) {
        int[] id = new int[1];
        GLES20.glGenFramebuffers(1, id, 0);
        GLES20.glBindFramebuffer(GLES20.GL_FRAMEBUFFER, id[0]);
        if (tex != 0) GLES20.glFramebufferTexture2D(GLES20.GL_FRAMEBUFFER, GLES20.GL_COLOR_ATTACHMENT0, GLES20.GL_TEXTURE_2D, tex, 0);
        return id[0];
    }
    private void check(String what) {
        int st = GLES20.glCheckFramebufferStatus(GLES20.GL_FRAMEBUFFER);
        if (st != GLES20.GL_FRAMEBUFFER_COMPLETE) fail(what + " buffer " + Integer.toHexString(st));
    }
    /** A small picture to draw into, smooth when read. Made again when its size changes. */
    private Target target(String name, int w, int h) {
        Target t = targets.get(name);
        if (t != null && t.w == w && t.h == h) return t;
        if (t != null) { GLES20.glDeleteFramebuffers(1, new int[] { t.fbo }, 0); GLES20.glDeleteTextures(1, new int[] { t.tex }, 0); }
        t = new Target(); t.w = w; t.h = h;
        t.tex = newTexture(w, h, GLES20.GL_LINEAR);
        t.fbo = newFbo(t.tex);
        check(name);
        targets.put(name, t);
        return t;
    }
    private void into(Target t) { GLES20.glBindFramebuffer(GLES20.GL_FRAMEBUFFER, t.fbo); GLES20.glViewport(0, 0, t.w, t.h); }
    /** One picture out of up to three others. */
    private Prog pass(String kind, Target to, int... from) {
        if (to != null) into(to);
        Prog p = prog(kind);
        GLES20.glUseProgram(p.id);
        for (int i = 0; i < from.length; i++) { bind(i, from[i]); p.i(i == 0 ? "uT" : i == 1 ? "uB" : "uC", i); }
        return p;
    }
    private void quad() {
        attribs(vboQuad);
        GLES20.glDrawArrays(GLES20.GL_TRIANGLES, 0, 6);
    }
    private Target blur(int src, String name, int w, int h, int times) {
        Target a = target(name + "a", w, h), b = target(name + "b", w, h);
        for (int i = 0; i < times; i++) {
            pass("BLUR", b, src).f("uD", 1f / w, 0); quad();
            pass("BLUR", a, b.tex).f("uD", 0, 1f / h); quad();
            src = a.tex;
        }
        return a;
    }

    /** What the scene is drawn into: a picture of the window's size with its depth, and the multisampled pair in front of it. */
    private int smp;                                                     // samples a pixel this frame: 0 or SAMPLES
    private void sceneBuffers(int w, int h) {
        if (sceneW != w || sceneH != h) { freeScene(); sceneW = w; sceneH = h; }
        int[] id = new int[1];
        if (sceneTex == 0) { sceneTex = newTexture(w, h, GLES20.GL_NEAREST); sceneFbo = newFbo(sceneTex); check("scene"); }
        if (smp == 0 && sceneDepth == 0) {
            GLES20.glGenRenderbuffers(1, id, 0); sceneDepth = id[0];
            GLES20.glBindRenderbuffer(GLES20.GL_RENDERBUFFER, sceneDepth);
            GLES20.glRenderbufferStorage(GLES20.GL_RENDERBUFFER, depth24 ? 0x81A6 /* DEPTH_COMPONENT24 */ : GLES20.GL_DEPTH_COMPONENT16, w, h);
            GLES20.glBindFramebuffer(GLES20.GL_FRAMEBUFFER, sceneFbo);
            GLES20.glFramebufferRenderbuffer(GLES20.GL_FRAMEBUFFER, GLES20.GL_DEPTH_ATTACHMENT, GLES20.GL_RENDERBUFFER, sceneDepth);
            check("scene depth");
        }
        if (smp > 0 && msFbo == 0) {
            GLES20.glGenRenderbuffers(1, id, 0); msColor = id[0];
            GLES20.glBindRenderbuffer(GLES20.GL_RENDERBUFFER, msColor);
            GLES30.glRenderbufferStorageMultisample(GLES20.GL_RENDERBUFFER, smp, 0x8058 /* RGBA8 */, w, h);
            GLES20.glGenRenderbuffers(1, id, 0); msDepth = id[0];
            GLES20.glBindRenderbuffer(GLES20.GL_RENDERBUFFER, msDepth);
            GLES30.glRenderbufferStorageMultisample(GLES20.GL_RENDERBUFFER, smp, 0x81A6, w, h);
            msFbo = newFbo(0);
            GLES20.glFramebufferRenderbuffer(GLES20.GL_FRAMEBUFFER, GLES20.GL_COLOR_ATTACHMENT0, GLES20.GL_RENDERBUFFER, msColor);
            GLES20.glFramebufferRenderbuffer(GLES20.GL_FRAMEBUFFER, GLES20.GL_DEPTH_ATTACHMENT, GLES20.GL_RENDERBUFFER, msDepth);
            check("multisample");
            if (at31 && !broken) {
                float[] at = new float[2];
                for (int i = 0; i < SAMPLES; i++) { GLES31.glGetMultisamplefv(0x8E50 /* SAMPLE_POSITION */, i, at, 0); if (at[0] > 0 || at[1] > 0) { smpX[i] = at[0] - 0.5f; smpY[i] = at[1] - 0.5f; } }
            }
        }
    }
    private void freeScene() {
        GLES20.glDeleteFramebuffers(2, new int[] { sceneFbo, msFbo }, 0);
        GLES20.glDeleteTextures(1, new int[] { sceneTex }, 0);
        GLES20.glDeleteRenderbuffers(3, new int[] { sceneDepth, msColor, msDepth }, 0);
        sceneTex = sceneFbo = sceneDepth = msFbo = msColor = msDepth = 0;
    }
    private int sceneFb() { return smp > 0 ? msFbo : sceneFbo; }
    private void resolve(int to) {
        GLES20.glBindFramebuffer(GLES30.GL_READ_FRAMEBUFFER, msFbo); GLES20.glBindFramebuffer(GLES30.GL_DRAW_FRAMEBUFFER, to);
        GLES30.glBlitFramebuffer(0, 0, sceneW, sceneH, 0, 0, sceneW, sceneH, GLES20.GL_COLOR_BUFFER_BIT, GLES20.GL_NEAREST);
    }

    // ------------------------------------------------------------------ a frame
    private Renderer3D r; private Scene3D s; private float[] mvp;
    private final float[] win = new float[4], haze = new float[3], deep = new float[3], eye = new float[3];
    private int W, H; private float halfH; private boolean lit, wet, hot, post;                                    // post: the room goes into a picture first, not straight to the window
    private int lmap, occ, occW, mirror, frame, lampFrame = -9, lampRoom = -1; private final float[] lampWin = { 0, 0, 1, 1 };

    /** Draws the room, all but the HUD. m: the camera with the user's depth in it; eye: where it looks from, in room pixels; false: refused, draw it plain. */
    boolean draw(Renderer3D r, Scene3D s, float[] m, float ex, float ey, float ez, boolean lit, int W, int H, float[] back) {
        this.r = r; this.s = s; this.mvp = m; this.W = W; this.H = H; this.lit = lit;
        eye[0] = ex; eye[1] = ey; eye[2] = ez;
        tick();
        halfH = Math.max(80f, 120f / (W / (float) H));
        wet = liquid && s.liquid > 0; hot = s.liquid >= 2;
        smp = clean && es3 ? SAMPLES : 0;
        post = light || wet || smp > 0;
        if (post) sceneBuffers(W, H);
        warm();
        if (broken) { GLES20.glBindFramebuffer(GLES20.GL_FRAMEBUFFER, 0); GLES20.glViewport(0, 0, W, H); return false; }
        colours();
        if (light || air) lamps();
        if (maps()) roomMaps();

        GLES20.glBindFramebuffer(GLES20.GL_FRAMEBUFFER, post ? sceneFb() : 0);
        GLES20.glViewport(0, 0, W, H);
        GLES20.glDisable(GLES20.GL_BLEND);
        GLES20.glEnable(GLES20.GL_DEPTH_TEST); GLES20.glDepthFunc(GLES20.GL_LESS); GLES20.glDepthMask(true);
        GLES20.glDisable(GLES20.GL_CULL_FACE);
        GLES20.glClearColor(back[0], back[1], back[2], post ? 0 : 1);
        GLES20.glClear(GLES20.GL_COLOR_BUFFER_BIT | GLES20.GL_DEPTH_BUFFER_BIT);
        GLES20.glColorMask(true, true, true, post);                      // a pixel's glow stays out of the window's own alpha
        scene();
        GLES20.glColorMask(true, true, true, true);
        if (post) {
            if (smp > 0) {
                GLES30.glInvalidateFramebuffer(GLES20.GL_FRAMEBUFFER, 1, new int[] { GLES20.GL_DEPTH_ATTACHMENT }, 0);
                resolve(sceneFbo);
                GLES30.glInvalidateFramebuffer(GLES30.GL_READ_FRAMEBUFFER, 1, new int[] { GLES20.GL_COLOR_ATTACHMENT0 }, 0);      // a phone's chip needn't write the samples out to memory
            }
            GLES20.glDisable(GLES20.GL_DEPTH_TEST); GLES20.glDisable(GLES20.GL_BLEND);
            int glow = light ? bloom(sceneTex) : 0;
            GLES20.glBindFramebuffer(GLES20.GL_FRAMEBUFFER, 0); GLES20.glViewport(0, 0, W, H);
            Prog p = light ? pass(wet ? "OUT WET" : "OUT", null, sceneTex, glow) : pass(wet ? "OUT WET" : "OUT", null, sceneTex);
            if (wet) { waver(p); bind(0, sceneTex); GLES20.glTexParameteri(GLES20.GL_TEXTURE_2D, GLES20.GL_TEXTURE_MAG_FILTER, GLES20.GL_LINEAR); GLES20.glTexParameteri(GLES20.GL_TEXTURE_2D, GLES20.GL_TEXTURE_MIN_FILTER, GLES20.GL_LINEAR); }
            quad();
            if (wet) { GLES20.glTexParameteri(GLES20.GL_TEXTURE_2D, GLES20.GL_TEXTURE_MAG_FILTER, GLES20.GL_NEAREST); GLES20.glTexParameteri(GLES20.GL_TEXTURE_2D, GLES20.GL_TEXTURE_MIN_FILTER, GLES20.GL_NEAREST); }
        }
        return true;
    }

    private void tick() {
        frame++;
        long now = System.nanoTime();
        time += Math.min(0.05f, (now - lastNs) / 1e9f); lastNs = now;
        if (testTime >= 0) time = testTime;
    }

    /** The way back from the screen to the plane of the liquid's front: the camera's matrix with z put in, turned round. */
    private void waver(Prog p) {
        float z = Scene3D.Z_FRONT + 1.5f, a = mvp[0], b = mvp[4], c = mvp[8] * z + mvp[12], d = mvp[1], e = mvp[5], f = mvp[9] * z + mvp[13], g = mvp[3], h = mvp[7], i = mvp[11] * z + mvp[15];
        float k = 1 / (a * (e * i - f * h) - b * (d * i - f * g) + c * (d * h - e * g));
        p.f("uX", (e * i - f * h) * k, (c * h - b * i) * k, (b * f - c * e) * k); p.f("uY", (f * g - d * i) * k, (a * i - c * g) * k, (c * d - a * f) * k); p.f("uZ", (d * h - e * g) * k, (b * g - a * h) * k, (a * e - b * d) * k);
        p.f("uSurf", s.liquidY); p.f("uTime", time); p.f("uScr", 120f / (halfH * W / H), 80f / halfH);
    }

    /** Every program these switches can need, now: compiled on first use, a room's first water would stop the picture for a moment. */
    private String warmed = "";
    private void warm() {
        String k = "" + light + liquid + shadow + air + clean + smp;
        if (k.equals(warmed) && !progs.isEmpty()) return;
        warmed = k;
        for (String p : new String[] { "FAR", "FAR SOLID", "MID", "MAIN", "SPRITE", "BLEND", "SKY", "OUT" }) prog(p);
        if (maps()) for (String p : new String[] { "MAP", "MAP SPRITE", "MAP OCC", "MAP OCC SPRITE", "BLUR", "ADD", "LAMPS" }) prog(p);
        if (light) prog("BRIGHT");
        if (liquid) for (String p : new String[] { "PANE", "TOP", "OUT WET", "MAP PLAIN", "MAP PLAIN SPRITE" }) prog(p);
        if (liquid && light) { prog("PANE GLOW"); prog("TOP GLOW"); }
        if (air) { prog("DUST"); prog("VAPOUR"); }
    }

    /** How much of BG3, BG2 and BG1 round the camera is lamp-bright, and how far each is turned down for it. A lamp is a small thing: where most of a
     *  layer is bright paint (Sector 3's desert, Sector 2's green walls), taking it all as lamps turned the room yellow. */
    final float[] share = new float[3], paint = { 1, 1, 1 };
    private final float[] glowOf = new float[256];
    private int paintRoom = -1;
    private static float step(float a, float b, float x) { x = Math.max(0, Math.min(1, (x - a) / (b - a))); return x * x * (3 - 2 * x); }
    private void lamps() {
        for (int i = 0; i < 256; i++) {
            int r = s.pal[i * 4] & 255, g = s.pal[i * 4 + 1] & 255, b = s.pal[i * 4 + 2] & 255; float a = Math.max(r, Math.max(g, b)) / 255f, c = Math.min(r, Math.min(g, b)) / 255f;
            glowOf[i] = (i & 15) == 0 ? 0 : step(0.72f, 0.97f, a) * step(0.45f, 0.85f, (a - c) / Math.max(a, 0.01f));      // the shader's glowOf
        }
        float f = 0, m = 0, w = 0; int n = 0, nm = 0, nw = 0;
        for (int i = 0; i < s.farTex.length; i += 67) { f += glowOf[s.farTex[i] & 255]; n++; }
        share[0] = s.farOn ? f / n : 0;
        for (int y = s.camY - 60; y < s.camY + 220; y += 7) for (int x = s.camX - 60; x < s.camX + 300; x += 7) {
            int o = (y & (Scene3D.TEX - 1)) * Scene3D.TEX + (x & (Scene3D.TEX - 1));
            if (s.mid.on && s.painted(s.mid, x >> 6, y >> 6)) { m += glowOf[s.mid.tex[o] & 255]; nm++; }
            if (s.painted(s.main, x >> 6, y >> 6)) { w += glowOf[s.main.tex[o] & 255]; nw++; }
        }
        share[1] = m / Math.max(1, nm); share[2] = w / Math.max(1, nw);
        int at = s.area << 8 | s.room;
        for (int i = 0; i < 3; i++) { float to = Math.min(1, LAMPS / Math.max(share[i], 1e-4f)); to *= to; paint[i] = at == paintRoom ? paint[i] + (to - paint[i]) * 0.1f : to; }     // eased as the view moves
        paintRoom = at;
    }
    /** The share of a layer that can be lamps at full strength. */
    private static final float LAMPS = 0.03f;

    /** The far layer's average colour, for the dust, and the liquid's body, from the art as its palette stands now. */
    private void colours() {
        float a = 0, b = 0, c = 0; int k = 0;
        if (air) {
            for (int i = 0; s.farOn && i < s.farTex.length; i += 31) { int p = s.farTex[i] & 255; if ((p & 15) == 0) continue; k++; a += s.pal[p * 4] & 255; b += s.pal[p * 4 + 1] & 255; c += s.pal[p * 4 + 2] & 255; }
            float n = Math.max(1, k) * 255f;
            if (k > 0) { haze[0] = a / n; haze[1] = b / n; haze[2] = c / n; }
            else { haze[0] = ((s.skyRgb >> 16) & 255) / 255f; haze[1] = ((s.skyRgb >> 8) & 255) / 255f; haze[2] = (s.skyRgb & 255) / 255f; }
        }
        if (!(liquid || air) || s.liquid == 0) return;
        a = b = c = 0; k = 0;
        boolean blocks = s.fore.on; int y0 = Math.round(-s.liquidY);
        for (int y = 20; y < 44; y++) for (int x = 0; x < 240; x++) {
            int p = (blocks ? s.fore.tex[((y0 + y) & (Scene3D.TEX - 1)) * Scene3D.TEX + ((s.camX + x) & (Scene3D.TEX - 1))] : s.sheetTex[(y + 64) * Scene3D.FAR_TEX + x]) & 255;
            if ((p & 15) == 0) continue;
            k++; a += s.pal[p * 4] & 255; b += s.pal[p * 4 + 1] & 255; c += s.pal[p * 4 + 2] & 255;
        }
        if (k == 0) return;                                              // its body isn't by the camera: as it was
        float n = 240 * 24 * 255f;                                       // clear pixels count: a body that's half gaps is half as thick
        deep[0] = a / n * s.foreSrc + 0.02f; deep[1] = b / n * s.foreSrc + 0.02f; deep[2] = c / n * s.foreSrc + 0.02f;
    }

    // ---- the room straight on, round the camera: light into one picture, what stands in its way into the other (BG1 red, figures green)
    private void roomMaps() {
        int[] q = s.reach();
        float k = Math.max(1, Math.max((Math.max(q[0], q[1]) + 60) / (MAP_W / 2f), (Math.max(q[2], q[3]) + 60) / (MAP_H / 2f)));   // zoomed out, the maps cover more
        k = (float) Math.ceil(k * 8) / 8;
        float g = GRID * k, w = MAP_W * k, h = MAP_H * k;
        win[0] = (float) Math.floor((s.camX + 120 - w / 2) / g + 0.5f) * g; win[1] = (float) Math.floor((-(s.camY + 80) - h / 2) / g + 0.5f) * g; win[2] = w; win[3] = h;
        float cx = win[0] + w / 2, cy = win[1] + h / 2;
        float[] o = new float[16], far = new float[16];
        o[0] = 2 / w; o[5] = 2 / h; o[10] = -1 / 500f; o[15] = 1; o[12] = -cx * o[0]; o[13] = -cy * o[5];
        GLES20.glDisable(GLES20.GL_DEPTH_TEST); GLES20.glDisable(GLES20.GL_BLEND);
        GLES20.glClearColor(0, 0, 0, 1);
        // the layers as squares of 64: those whose art the torus holds
        int[][] at = { quads(s.mid), null, null }; int base = n;
        at[1] = quadsMore(s.main); at[2] = quadsMore(s.fore);
        send(vboMap, GLES20.GL_STREAM_DRAW);

        Target e = target("emit", MAP_W, MAP_H);
        into(e); GLES20.glClear(GLES20.GL_COLOR_BUFFER_BIT);
        Prog p = mapProg("MAP", o);
        p.f("uSurf", s.liquid > 0 ? s.liquidY : -1e6f); p.f("uEmit", -1);
        if (s.farOn && s.farBlendDst == 0 && s.farBlendSrc >= 1) {       // BG3's lamps, where the 2D picture has them
            float f = 1 / s.farScale, vx = s.camX + 120, vy = -(s.camY + 80); System.arraycopy(o, 0, far, 0, 16);
            far[0] *= f; far[5] *= f; far[12] = o[12] + (o[0] - far[0]) * vx - s.farOx * far[0]; far[13] = o[13] + (o[5] - far[5]) * vy - s.farOy * far[5];
            p.f("uPaint", paint[0]); p.m("uMvp", far); bind(0, r.farTex); attribs(r.vboFar); GLES20.glDrawArrays(GLES20.GL_TRIANGLES, 0, 6); p.m("uMvp", o);
        }
        p.f("uPaint", paint[1]);
        if (s.mid.on) layerQuads(r.midTex, at[0]);
        p.f("uPaint", paint[2]);
        layerQuads(r.mainTex, at[1]);
        sprites(mapProg("MAP SPRITE", o));
        if (s.fore.on && s.foreSlot == 1) {
            GLES20.glUseProgram(p.id);
            p.f("uEmit", hot ? 0.62f : -1);
            GLES20.glEnable(GLES20.GL_BLEND); GLES20.glBlendColor(0, 0, 0, s.foreDst); GLES20.glBlendFunc(GLES20.GL_ONE, GLES20.GL_CONSTANT_ALPHA);
            layerQuads(r.foreTex, at[2]);
            GLES20.glDisable(GLES20.GL_BLEND);
        }
        if (wet) {
            Target v = target("mirror", MAP_W / 2, MAP_H / 2);
            into(v); GLES20.glClearColor(((s.skyRgb >> 16) & 255) / 255f, ((s.skyRgb >> 8) & 255) / 255f, (s.skyRgb & 255) / 255f, 1); GLES20.glClear(GLES20.GL_COLOR_BUFFER_BIT); GLES20.glClearColor(0, 0, 0, 1);
            p = mapProg("MAP PLAIN", o);
            if (s.farOn && s.farBlendDst == 0 && s.farBlendSrc >= 1) { p.m("uMvp", far); bind(0, r.farTex); attribs(r.vboFar); GLES20.glDrawArrays(GLES20.GL_TRIANGLES, 0, 6); p.m("uMvp", o); }
            if (s.mid.on) layerQuads(r.midTex, at[0]);
            layerQuads(r.mainTex, at[1]);
            sprites(mapProg("MAP PLAIN SPRITE", o));
            mirror = v.tex;
        }
        if (light || air) {
            Target a = blur(e.tex, "l1", 172, 128, 2), b = blur(a.tex, "l2", 86, 64, 2), c = blur(b.tex, "l3", 43, 32, 2);
            Target l = target("light" + (frame & 1), 172, 128), was = target("light" + (~frame & 1), 172, 128);
            boolean follows = lampFrame == frame - 1 && lampRoom == paintRoom;
            Prog q2 = pass("LAMPS", l, a.tex, b.tex, c.tex); q2.f("uW", 1.25f, 1.05f, 0.85f); bind(3, was.tex); q2.i("uP", 3); q2.f("uKeep", follows ? 0.7f : 0);
            q2.f("uWas", (win[0] - lampWin[0]) / lampWin[2], (win[1] - lampWin[1]) / lampWin[3], win[2] / lampWin[2], win[3] / lampWin[3]); quad();
            lmap = l.tex; lampFrame = frame; lampRoom = paintRoom; System.arraycopy(win, 0, lampWin, 0, 4);
        } else lmap = r.palTex;
        if (shadow || wet) {
            Target v = target("occ", MAP_W, MAP_H);
            into(v); GLES20.glClear(GLES20.GL_COLOR_BUFFER_BIT);
            GLES20.glColorMask(true, false, false, false);
            mapProg("MAP OCC", o); layerQuads(r.mainTex, at[1]);
            GLES20.glColorMask(false, true, false, false);
            sprites(mapProg("MAP OCC SPRITE", o));
            GLES20.glColorMask(true, true, true, true);
            occ = blur(v.tex, "o1", MAP_W, MAP_H, 1).tex;
            occW = shadow ? blur(occ, "o2", 86, 64, 2).tex : occ;
        } else occ = occW = r.palTex;
    }
    private Prog mapProg(String kind, float[] o) {
        Prog p = prog(kind);
        GLES20.glUseProgram(p.id);
        p.m("uMvp", o); p.i("uTex", 0); p.i("uPal", 1); p.i("uMask", 2);
        bind(1, r.palTex); bind(2, r.mainTex);
        return p;
    }
    private void layerQuads(int tex, int[] at) {
        if (at[1] == 0) return;
        bind(0, tex); attribs(vboMap); GLES20.glDrawArrays(GLES20.GL_TRIANGLES, at[0], at[1]);
    }
    private void sprites(Prog p) {
        if (s.nSprites <= s.nWall) return;
        bind(0, r.atlasTex); attribs(r.vboDyn); GLES20.glDrawArrays(GLES20.GL_TRIANGLES, s.nWall, s.nSprites - s.nWall);
    }
    private int[] quads(Scene3D.Layer l) { n = 0; return quadsMore(l); }
    private int[] quadsMore(Scene3D.Layer l) {
        int first = n / 7, c = Scene3D.CH;
        if (l.on) for (int y = (int) Math.floor(-(win[1] + win[3]) / c); y <= (int) Math.floor(-win[1] / c); y++)
            for (int x = (int) Math.floor(win[0] / c); x <= (int) Math.floor((win[0] + win[2]) / c); x++) {
                if (!s.painted(l, x, y)) continue;
                float x0 = x * c, y0 = -y * c, x1 = x0 + c, y1 = y0 - c, T = Scene3D.TEX;
                vert(x0, y1, 0, x0 / T, -y1 / T, 1, 2); vert(x1, y1, 0, x1 / T, -y1 / T, 1, 2); vert(x1, y0, 0, x1 / T, -y0 / T, 1, 2);
                vert(x0, y1, 0, x0 / T, -y1 / T, 1, 2); vert(x1, y0, 0, x1 / T, -y0 / T, 1, 2); vert(x0, y0, 0, x0 / T, -y0 / T, 1, 2);
            }
        return new int[] { first, n / 7 - first };
    }

    // ---- the scene, in Renderer3D's order
    /** A scene program, with everything it can ask for. */
    private Prog on(String kind, int tex, float size) {
        Prog p = prog(kind);
        GLES20.glUseProgram(p.id);
        p.m("uMvp", mvp); p.i("uTex", 0); p.i("uPal", 1); p.i("uMask", 2);
        p.f("uFade", s.fadeR, s.fadeG, s.fadeB, s.fadeA); p.f("uKeep", s.keep[0], s.keep[1], s.keep[2], s.keep[3]);
        p.f("uLightOn", lit ? 1 : 0); p.f("uLight", s.lightX, s.lightY, 1);
        p.f("uTexSize", size, size);
        if (maps()) {
            p.i("uLmap", 3); p.i("uOcc", 4); p.i("uOccW", 5);
            p.f("uWin", win[0], win[1], 1 / win[2], 1 / win[3]);
        }
        p.f("uEye", eye[0], eye[1], eye[2]);
        p.f("uSurf", s.liquid > 0 ? s.liquidY : -1e6f); p.f("uLiqGlow", hot ? 1 : 0);
        p.f("uPaint", kind.startsWith("FAR") ? paint[0] : kind.equals("MID") ? paint[1] : paint[2]);
        if (smp > 0 && maskShader > 0) { p.f("uSmpX", smpX[0], smpX[1], smpX[2], smpX[3]); p.f("uSmpY", smpY[0], smpY[1], smpY[2], smpY[3]); }
        bind(0, tex);
        return p;
    }
    private void seeThrough(float dst) {
        GLES20.glEnable(GLES20.GL_BLEND); GLES20.glBlendColor(0, 0, 0, dst); GLES20.glBlendFunc(GLES20.GL_ONE, GLES20.GL_CONSTANT_ALPHA);
    }
    private void chunks(Scene3D.Layer l) {
        for (int i = 0, c = l.active.size(); i < c; i++) {
            Scene3D.Chunk k = l.active.get(i);
            if (k.slot < 0) continue;
            attribs(k.slot);
            GLES20.glDrawArrays(GLES20.GL_TRIANGLES, 0, k.n);
        }
    }

    private void scene() {
        bind(1, r.palTex); bind(2, r.mainTex);
        if (maps()) { bind(3, lmap); bind(4, occ); bind(5, occW); }
        if (s.skyGrad) sky();
        boolean farLast = s.farOn && r.farSolid && s.farBlendDst == 0 && s.farBlendSrc >= 1 && s.midDst == 0 && s.midSrc >= 1 && s.foreSlot != 3 && s.nDeep <= s.nWall;
        if (s.farOn && !farLast) far();
        if (s.foreSlot == 3) fore(false);
        if (s.nDeep > s.nWall) {
            GLES20.glDisable(GLES20.GL_DEPTH_TEST);
            group(s.nWall, s.fDeep, s.nDeep);
            GLES20.glEnable(GLES20.GL_DEPTH_TEST);
        }
        if (s.mid.on) {
            boolean blend = s.midDst > 0 || s.midSrc < 1;
            Prog p = on(blend ? "BLEND" : "MID", r.midTex, Scene3D.TEX);
            if (blend) { p.f("uBlend", s.midSrc, s.midDst); seeThrough(s.midDst); GLES20.glDepthMask(false); }
            chunks(s.mid);
            if (blend) { GLES20.glDisable(GLES20.GL_BLEND); GLES20.glDepthMask(true); }
        }
        on("MAIN", r.mainTex, Scene3D.TEX);
        chunks(s.main);
        if (farLast) far();                                              // only what shows of it is worked out
        if (s.foreWall) fore(false);
        if (s.nWall > 0) {
            on("SPRITE", r.atlasTex, Scene3D.ATLAS); attribs(r.vboDyn);
            GLES20.glDepthMask(false); GLES20.glDrawArrays(GLES20.GL_TRIANGLES, 0, s.nWall); GLES20.glDepthMask(true);
        }
        if (s.liquid > 0) liquidQuads();
        if (wet) {                                                       // the liquid's top, over the walls that stand in it
            GLES20.glDepthMask(!(light && hot)); through(); liq(on("TOP", r.mainTex, Scene3D.TEX)); attribs(vboLiq); GLES20.glDrawArrays(GLES20.GL_TRIANGLES, 0, 6);
            if (light && hot) { GLES20.glDepthMask(true); glowOnly(); liq(on("TOP GLOW", r.mainTex, Scene3D.TEX)); GLES20.glDrawArrays(GLES20.GL_TRIANGLES, 0, 6); glowDone(); }
            GLES20.glDisable(GLES20.GL_BLEND);
        } else if (s.sheetOn && s.nTop > 0) sheet(s.nSheet, s.nTop);
        if (air) { dust(); vapour(12, 24); }

        GLES20.glClear(GLES20.GL_DEPTH_BUFFER_BIT);
        group(s.nDeep, s.fBehind, s.nBehind);
        if (s.foreSlot == 1 && !s.foreWall) {
            GLES20.glDisable(GLES20.GL_DEPTH_TEST);
            fore(wet);
            GLES20.glEnable(GLES20.GL_DEPTH_TEST);
        }
        group(s.nBehind, s.fFront, s.nSprites);
        if (air) { GLES20.glDisable(GLES20.GL_DEPTH_TEST); vapour(36, 6); GLES20.glEnable(GLES20.GL_DEPTH_TEST); }
    }
    private void far() {
        boolean blend = s.farBlendDst > 0 || s.farBlendSrc < 1;
        Prog p = on(blend ? "BLEND" : r.farSolid ? "FAR SOLID" : "FAR", r.farTex, Scene3D.FAR_TEX);
        float lcx = s.camX + 120, lcy = -(s.camY + 80), fk = s.farScale;
        p.f("uLight", lcx + s.farOx + (s.lightX - lcx) * fk, lcy + s.farOy + (s.lightY - lcy) * fk, fk);
        if (blend) { p.f("uBlend", s.farBlendSrc, s.farBlendDst); seeThrough(s.farBlendDst); }
        attribs(r.vboFar); GLES20.glDrawArrays(GLES20.GL_TRIANGLES, 0, 6);
        if (blend) GLES20.glDisable(GLES20.GL_BLEND);
    }
    private void group(int first, int faces, int end) {
        if (end <= first) return;
        on("SPRITE", r.atlasTex, Scene3D.ATLAS);
        attribs(r.vboDyn);
        if (faces > first) {
            GLES20.glEnable(GLES20.GL_POLYGON_OFFSET_FILL); GLES20.glPolygonOffset(1, 4);
            GLES20.glDrawArrays(GLES20.GL_TRIANGLES, first, faces - first);
            GLES20.glDisable(GLES20.GL_POLYGON_OFFSET_FILL);
        }
        GLES20.glDepthFunc(GLES20.GL_ALWAYS);
        GLES20.glDrawArrays(GLES20.GL_TRIANGLES, faces, end - faces);
        GLES20.glDepthFunc(GLES20.GL_LESS);
    }
    /** BG0: a liquid's front reads what's behind it from the copy, so it's drawn as it comes out; anything else blends as on the GBA. */
    private void fore(boolean pane) {
        if (s.sheetOn) { if (pane) pane(true); else sheet(0, s.nSheet); return; }
        if (!s.fore.on || s.fore.active.isEmpty()) return;
        if (pane) { pane(false); return; }
        boolean blend = s.foreDst > 0 || s.foreSrc < 1;
        on("BLEND", r.foreTex, Scene3D.TEX).f("uBlend", s.foreSrc, s.foreDst);
        if (blend) { seeThrough(s.foreDst); GLES20.glDepthMask(false); }
        chunks(s.fore);
        if (blend) { GLES20.glDisable(GLES20.GL_BLEND); GLES20.glDepthMask(true); }
    }
    private void sheet(int first, int count) {
        if (count <= 0) return;
        boolean blend = s.foreDst > 0 || s.foreSrc < 1;
        on("BLEND", r.sheetTex, Scene3D.FAR_TEX).f("uBlend", s.foreSrc, s.foreDst);
        if (blend) { seeThrough(s.foreDst); GLES20.glDepthMask(false); }
        attribs(r.vboSheet); GLES20.glDrawArrays(GLES20.GL_TRIANGLES, first, count);
        if (blend) { GLES20.glDisable(GLES20.GL_BLEND); GLES20.glDepthMask(true); }
    }
    /** The liquid's colour, over as much of what's behind it as its own alpha lets through. What glowed there doesn't any more. */
    private void through() { GLES20.glEnable(GLES20.GL_BLEND); GLES20.glBlendFuncSeparate(GLES20.GL_ONE, GLES20.GL_SRC_ALPHA, GLES20.GL_ZERO, GLES20.GL_ZERO); }
    private void glowOnly() { GLES20.glDisable(GLES20.GL_BLEND); GLES20.glColorMask(false, false, false, true); }
    private void glowDone() { GLES20.glColorMask(true, true, true, post); }
    private void pane(boolean sheet) {
        GLES20.glDepthMask(false);
        through(); pane(sheet, "PANE"); GLES20.glDisable(GLES20.GL_BLEND);
        if (light && hot) { glowOnly(); pane(sheet, "PANE GLOW"); glowDone(); }
        GLES20.glDepthMask(true);
    }
    private void pane(boolean sheet, String kind) {
        Prog p = on(kind, sheet ? r.sheetTex : r.foreTex, sheet ? Scene3D.FAR_TEX : Scene3D.TEX);
        liq(p);
        p.f("uBlend", s.foreSrc, s.foreDst);
        p.f("uFloorY", sheet ? -1e6f : -(s.roomH - 2) * 16); p.f("uBody", 0);
        if (sheet) { attribs(r.vboSheet); GLES20.glDrawArrays(GLES20.GL_TRIANGLES, 0, s.nSheet); }
        else { chunks(s.fore); p.f("uBody", 1); attribs(vboLiq); GLES20.glDrawArrays(GLES20.GL_TRIANGLES, 6, 6); }
    }
    private void liq(Prog p) {
        bind(6, mirror); p.i("uScn", 6); GLES20.glActiveTexture(GLES20.GL_TEXTURE0);
        p.f("uTime", time); p.f("uSurf", s.liquidY); p.f("uDeep", deep[0], deep[1], deep[2]); p.f("uLiqGlow", hot ? 1 : 0); p.f("uMurk", MURK[s.liquid]);
    }
    /** A liquid's own shapes: its top (6 vertices), the fill under the room (6), and sheets of vapour, four in the room and one in front (30). */
    private void liquidQuads() {
        float cx = s.camX + 120, x0 = cx - 700, x1 = cx + 700, y = s.liquidY, f = -(s.roomH - 2) * 16;
        n = 0;
        for (float[] c : new float[][] { { x0, 16.4f }, { x1, 16.4f }, { x1, -33 }, { x0, 16.4f }, { x1, -33 }, { x0, -33 } }) vert(c[0], y, c[1], 0, 0, 1, 2);
        face(x0, f - 700, x1, f, 16.5f);
        for (float z : new float[] { -26, -14, -2, 10, 17 }) face(x0, y - 1, x1, y + 40, z);
        send(vboLiq, GLES20.GL_STREAM_DRAW);
    }
    private void face(float x0, float y0, float x1, float y1, float z) {
        vert(x0, y0, z, 0, 0, 1, 2); vert(x1, y0, z, 0, 0, 1, 2); vert(x1, y1, z, 0, 0, 1, 2); vert(x0, y0, z, 0, 0, 1, 2); vert(x1, y1, z, 0, 0, 1, 2); vert(x0, y1, z, 0, 0, 1, 2);
    }
    private void sky() {
        float v = 160f / 256f;
        Prog p = on("SKY", r.skyTex, 256);
        p.m("uMvp", new float[] { 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1 });
        n = 0;
        vert(-1, -1, 0, 0, v, 1, 2); vert(1, -1, 0, 1, v, 1, 2); vert(1, 1, 0, 1, 0, 1, 2); vert(-1, -1, 0, 0, v, 1, 2); vert(1, 1, 0, 1, 0, 1, 2); vert(-1, 1, 0, 0, 0, 1, 2);
        send(vboLiq, GLES20.GL_STREAM_DRAW); attribs(vboLiq);
        GLES20.glDisable(GLES20.GL_DEPTH_TEST); GLES20.glDrawArrays(GLES20.GL_TRIANGLES, 0, 6); GLES20.glEnable(GLES20.GL_DEPTH_TEST);
    }

    // ---- AIR: added to the picture, never to its glow
    private Prog airy(String kind) {
        Prog p = prog(kind);
        GLES20.glUseProgram(p.id);
        p.m("uMvp", mvp); p.f("uTime", time); p.f("uFadeA", s.fadeA); p.f("uLightOn", lit ? 1 : 0); p.f("uLight", s.lightX, s.lightY, 1);
        GLES20.glEnable(GLES20.GL_BLEND); GLES20.glBlendFunc(GLES20.GL_ONE, GLES20.GL_ONE); GLES20.glColorMask(true, true, true, false); GLES20.glDepthMask(false);
        return p;
    }
    private void airyEnd() { GLES20.glDepthMask(true); GLES20.glColorMask(true, true, true, post); GLES20.glDisable(GLES20.GL_BLEND); }
    private void dust() { dust(airy("DUST")); }
    private void dust(Prog p) {
        p.i("uLmap", 3); p.f("uWin", win[0], win[1], 1 / win[2], 1 / win[3]); p.f("uHaze", haze[0], haze[1], haze[2]);
        p.f("uC", s.camX + 120, -(s.camY + 80)); p.f("uPx", H / (2 * halfH) * 0.62f);
        GLES20.glBindBuffer(GLES20.GL_ARRAY_BUFFER, vboDust);
        for (int i = 1; i < 4; i++) GLES20.glDisableVertexAttribArray(i);
        GLES20.glEnableVertexAttribArray(0); GLES20.glVertexAttribPointer(0, 4, GLES20.GL_FLOAT, false, 16, 0);
        GLES20.glDrawArrays(GLES20.GL_POINTS, 0, DUST);
        airyEnd();
    }
    private void vapour(int first, int count) {
        if (s.liquid < 2) return;
        Prog p = airy("VAPOUR");
        p.f("uSurf", s.liquidY); p.f("uDeep", deep[0], deep[1], deep[2]);
        attribs(vboLiq); GLES20.glDrawArrays(GLES20.GL_TRIANGLES, first, count);
        airyEnd();
    }

    /** The bright things' glow, the same width on any screen. */
    private int bloom(int from) {
        int h = Math.round(3 * halfH), w = Math.max(1, Math.round(h * W / (float) H));
        Target b = target("bright", w, h);
        pass("BRIGHT", b, from).f("uD", 0.25f / w, 0.25f / h); quad();
        Target b1 = blur(b.tex, "b1", w, h, 1), b2 = blur(b1.tex, "b2", w >> 1, h >> 1, 2), b3 = blur(b2.tex, "b3", w >> 2, h >> 2, 2), o = target("bloom", w, h);
        pass("ADD", o, b1.tex, b2.tex, b3.tex).f("uW", 0.35f, 0.42f, 0.5f); quad();
        return o.tex;
    }
    // ------------------------------------------------------------------ 2D (0.26)
    /** The picture and what each of its pixels is, 512 x 256 each. */
    private int flatPic, flatCls; private float amt;
    /** The picture's height, and the most times that it's worked on at: enough for light and shadow to be smooth, and few enough for any phone. */
    private static final int ROWS = 160, TIMES = 4;

    /** 2D's picture with the effects, into at (left, top, right, bottom) of the window. pic: w x 160, RGB565; cls: its classes; both only when fresh. room: s is
     *  built from the same frame; false (a menu, the title, a door): the picture as it is, only CLEAN's even pixels. false back: refused. */
    boolean flat(Renderer3D r, Scene3D s, boolean room, ByteBuffer pic, ByteBuffer cls, int w, boolean fresh, float[] at, int W, int H) {
        this.r = r; this.s = s; lit = false; smp = 0; post = true; halfH = ROWS / 2f;
        tick();
        wet = liquid && room && s.liquid > 0; hot = s.liquid >= 2;
        String k = "flat" + light + liquid + shadow + air + clean;
        if (!k.equals(warmed) || progs.isEmpty()) {
            warmed = k;
            for (String p : new String[] { "FLAT", "FLAT LAST" }) prog(p);
            if (maps()) for (String p : new String[] { "MAP", "MAP SPRITE", "MAP OCC", "MAP OCC SPRITE", "BLUR", "ADD", "LAMPS" }) prog(p);
            if (light) prog("BRIGHT");
            if (liquid) for (String p : new String[] { "MAP PLAIN", "MAP PLAIN SPRITE" }) prog(p);
            if (air) prog("FLAT DUST");
        }
        if (flatPic == 0) {
            flatPic = newTexture(512, 256, GLES20.GL_NEAREST); GLES20.glTexImage2D(GLES20.GL_TEXTURE_2D, 0, GLES20.GL_RGB, 512, 256, 0, GLES20.GL_RGB, GLES20.GL_UNSIGNED_SHORT_5_6_5, null);
            flatCls = newTexture(512, 256, GLES20.GL_NEAREST); GLES20.glTexImage2D(GLES20.GL_TEXTURE_2D, 0, GLES20.GL_LUMINANCE, 512, 256, 0, GLES20.GL_LUMINANCE, GLES20.GL_UNSIGNED_BYTE, null);
        }
        if (fresh) {
            GLES20.glPixelStorei(GLES20.GL_UNPACK_ALIGNMENT, 1);
            bind(7, flatPic); GLES20.glTexSubImage2D(GLES20.GL_TEXTURE_2D, 0, 0, 0, w, ROWS, GLES20.GL_RGB, GLES20.GL_UNSIGNED_SHORT_5_6_5, pic);
            if (room) { bind(7, flatCls); GLES20.glTexSubImage2D(GLES20.GL_TEXTURE_2D, 0, 0, 0, w, ROWS, GLES20.GL_LUMINANCE, GLES20.GL_UNSIGNED_BYTE, cls); }
        }
        amt = !room ? 0 : testTime >= 0 ? 1 : Math.min(1, amt + 0.1f);                 // they come in over a few frames after a door or a menu
        boolean work = room && maps() && !broken; int glow = 0, from = flatPic, times = 1;
        GLES20.glDisable(GLES20.GL_CULL_FACE); GLES20.glDisable(GLES20.GL_DEPTH_TEST); GLES20.glDisable(GLES20.GL_BLEND);
        if (work) {
            colours();
            if (light || air) lamps();
            roomMaps();
            times = Math.max(1, Math.min(TIMES, (int) Math.ceil((at[3] - at[1]) / ROWS)));
            Target t = target("flat", w * times, ROWS * times); this.W = t.w; this.H = t.h;
            GLES20.glDisable(GLES20.GL_BLEND);
            Prog p = pass("FLAT", t, flatPic);
            unit(p, "uC", 1, flatCls); unit(p, "uLmap", 2, lmap); unit(p, "uOcc", 3, occ); unit(p, "uOccW", 4, occW); unit(p, "uScn", 5, wet ? mirror : lmap); unit(p, "uEmitted", 6, targets.get("emit").tex);
            p.f("uWin", win[0], win[1], 1 / win[2], 1 / win[3]); place(p, w); p.f("uTexK", w / 512f, ROWS / 256f);
            p.f("uDeep", deep[0], deep[1], deep[2]); veil(); p.f("uVeil", veil[0], veil[1], veil[2]); p.f("uPaints", paint[0], paint[1], paint[2]); p.f("uLiqGlow", hot && s.liquid > 0 ? 1 : 0); p.f("uMurk", MURK[s.liquid]); p.f("uAmt", amt); p.f("uFadeA", s.fadeA);
            quad();
            if (air) {
                eye[0] = s.camX + 120; eye[1] = -(s.camY + 80); mvp = Renderer3D.mvp(w, ROWS, 0, 0, 1, eye[0], eye[1]);
                p = airy("FLAT DUST"); unit(p, "uCls", 1, flatCls); unit(p, "uLmap", 3, lmap);
                p.f("uScr", w / 512f / t.w, ROWS / 256f / t.h, 0, ROWS / 256f); p.f("uFadeA", 1 - (1 - s.fadeA) * amt);
                dust(p);
            }
            GLES20.glDisable(GLES20.GL_BLEND);
            if (light) glow = bloom(t.tex);
            from = t.tex;
        }
        this.W = W; this.H = H;
        GLES20.glBindFramebuffer(GLES20.GL_FRAMEBUFFER, 0); GLES20.glViewport(0, 0, W, H);
        GLES20.glClearColor(0, 0, 0, 1); GLES20.glClear(GLES20.GL_COLOR_BUFFER_BIT | GLES20.GL_DEPTH_BUFFER_BIT);
        if (broken) return false;
        int x0 = Math.round(at[0]), x1 = Math.round(at[2]), y0 = Math.round(at[1]), y1 = Math.round(at[3]);
        GLES20.glViewport(x0, H - y1, x1 - x0, y1 - y0);
        Prog p = pass("FLAT LAST", null, from); unit(p, "uC", 1, flatCls); unit(p, "uB", 2, glow != 0 ? glow : from); bind(0, from);
        int filter = work && clean ? GLES20.GL_LINEAR : GLES20.GL_NEAREST;
        GLES20.glTexParameteri(GLES20.GL_TEXTURE_2D, GLES20.GL_TEXTURE_MIN_FILTER, filter); GLES20.glTexParameteri(GLES20.GL_TEXTURE_2D, GLES20.GL_TEXTURE_MAG_FILTER, filter);
        place(p, w); p.f("uArt", w, ROWS, 0.5f / times); p.f("uStep", w / (float) Math.max(1, x1 - x0), ROWS / (float) Math.max(1, y1 - y0));
        if (work) p.f("uMap", 1, 1, 0, 0); else p.f("uMap", w / 512f, -ROWS / 256f, 0, ROWS / 256f);
        p.f("uWet", wet && work ? amt : 0); p.f("uGlow", glow != 0 ? 1 : 0);
        quad();
        GLES20.glViewport(0, 0, W, H);
        return true;
    }
    /** What a see-through BG0 that isn't a liquid adds to the picture: its average colour on the screen, as strong as it's blended. */
    private final float[] veil = new float[3];
    private void veil() {
        veil[0] = veil[1] = veil[2] = 0;
        if (s.liquid > 0 || s.foreDst <= 0 || !(s.sheetOn && s.nSheet > 0 || s.fore.on)) return;
        float a = 0, b = 0, c = 0; int n = 0; float[] q = s.sheet;
        for (int y = 3; y < ROWS; y += 7) for (int x = 3; x < 240; x += 7) {
            int k;
            if (s.sheetOn) {
                float u = q[3] + (s.camX + x - q[0]) * (q[17] - q[3]) / (q[14] - q[0]), v = q[18] + (s.camY + y + q[15]) * (q[4] - q[18]) / (q[15] - q[1]);     // its first rectangle: corners 0 (left, bottom) and 2 (right, top)
                k = s.sheetTex[((int) Math.floor(v * Scene3D.FAR_TEX) & (Scene3D.FAR_TEX - 1)) * Scene3D.FAR_TEX + ((int) Math.floor(u * Scene3D.FAR_TEX) & (Scene3D.FAR_TEX - 1))] & 255;
            } else k = s.fore.tex[((s.camY + y) & (Scene3D.TEX - 1)) * Scene3D.TEX + ((s.camX + x) & (Scene3D.TEX - 1))] & 255;
            if ((k & 15) == 0) continue;
            n++; a += s.pal[k * 4] & 255; b += s.pal[k * 4 + 1] & 255; c += s.pal[k * 4 + 2] & 255;
        }
        if (n > 0) { float g = s.foreSrc * (1 - s.fadeA) / (n * 255f); veil[0] = a * g; veil[1] = b * g; veil[2] = c * g; }
    }
    /** Where the picture is in the room, and the clock. */
    private void place(Prog p, int w) {
        p.f("uAt", s.camX + 120 - w / 2f, -s.camY, w, ROWS); p.f("uSurf", wet || air && s.liquid > 0 ? s.liquidY : -1e6f); p.f("uTime", time);
    }
    private static void unit(Prog p, String name, int i, int tex) { bind(i, tex); p.i(name, i); }

    /** For SHOW FPS and the log. */
    String describe() {
        return broken ? "EFFECTS REFUSED" : (light ? "L" : "") + (liquid ? "W" : "") + (shadow ? "S" : "") + (air ? "A" : "") + (clean ? smp > 0 ? "C4" : "C" : "");
    }
}
