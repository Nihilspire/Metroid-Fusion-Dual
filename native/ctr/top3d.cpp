/* top3d.cpp - Fusion Dual 3DS's top screen. The flat picture is one quad (Fire Emblem Dual 3DS's, from SMA Dual 3DS). The 3D room is Scene3D, made from
 * Scene3D.java by tools/java2cpp.py so there's one source, built on its own thread from a copy of the game's memory and drawn here with citro3d in
 * Renderer3D.java's order. The emulator never waits for it: the scene takes the newest frame when it's free, and a frame the GPU has no room for is skipped.
 *
 * What changes on this GPU, which has no pixel shaders:
 *  - Renderer3D keeps the terrain as palette indices and looks the colours up per pixel. Here the scene's thread does the look-up itself, into RGBA5551
 *    textures (which hold GBA colours exactly) written straight in the GPU's tiled order. It converts only the 8x8 tiles that changed, and when the palette
 *    changes, only the tiles that use a palette row that changed (each tile remembers its rows).
 *  - The fragment shader's work is the texture combiner's: BG1's mask (a second texture, BG1's own, at the pixel's place in the room), the side faces' dark
 *    crevice, the GBA's blend (constant blend factors), the fade (BLDY) and LIGHT ON SAMUS (a third texture, a radial falloff laid flat on the room).
 *  - The depth clear before the sprites is two depth ranges: the room draws into the back half, sprites into the front half.
 *  - Sprites go in the game's order by drawing, not by depth, as Renderer3D.drawSprites (Android 0.14): a group's sides by depth, then its fronts over each other.
 *  - Each layer's chunks are joined into one vertex buffer when the set in view changes, so the main core issues a handful of draws, not hundreds.
 * Stereoscopic 3D from the slider: two eyes, with the screen's plane at the room's middle. */
#include <3ds.h>
#include <citro3d.h>
#include <string.h>
#include <stdio.h>
#include <math.h>
#include <vector>
#include "scene3d_gen.h"
#include "dual3ds.h"
#include "gbacore.h"
#include "top3d.h"
/* No C++ runtime: Scene3D only wants these, and the 3DSX loader chokes on what libstdc++'s unwinding brings in (Fire Emblem Dual 3DS) */
#include <new>
void *operator new(size_t n) { return malloc(n ? n : 1); }
void *operator new[](size_t n) { return malloc(n ? n : 1); }
void *operator new(size_t n, const std::nothrow_t &) noexcept { return malloc(n ? n : 1); }
void *operator new[](size_t n, const std::nothrow_t &) noexcept { return malloc(n ? n : 1); }
void operator delete(void *p, const std::nothrow_t &) noexcept { free(p); }
void operator delete(void *p) noexcept { free(p); }
void operator delete[](void *p) noexcept { free(p); }
void operator delete(void *p, size_t) noexcept { free(p); }
void operator delete[](void *p, size_t) noexcept { free(p); }
namespace std { void __throw_length_error(const char *) { abort(); } void __throw_bad_alloc() { abort(); } void __throw_out_of_range_fmt(const char *, ...) { abort(); } void __throw_bad_array_new_length() { abort(); } void __throw_logic_error(const char *) { abort(); } }
extern "C" void __cxa_pure_virtual() { abort(); }

extern "C" { extern const u8 quad_shbin[]; extern const u32 quad_shbin_size; extern const u8 scene_shbin[]; extern const u32 scene_shbin_size; }

#define OUT_SCREEN (GX_TRANSFER_IN_FORMAT(GX_TRANSFER_FMT_RGB8) | GX_TRANSFER_OUT_FORMAT(GX_TRANSFER_FMT_RGB8))
#define TEX_565 (GX_TRANSFER_IN_FORMAT(GX_TRANSFER_FMT_RGB565) | GX_TRANSFER_OUT_FORMAT(GX_TRANSFER_FMT_RGB565) | GX_TRANSFER_OUT_TILED(1) | GX_TRANSFER_FLIP_VERT(1))

static C3D_RenderTarget *targetL, *targetR, *targetBig;      /* targetBig: the flat picture at twice its size (texBig), for SMOOTH SCALING */
static DVLB_s *dvlbQ, *dvlbS;
static shaderProgram_s progQ, progS;
static int uProjQ, uMvp, uKmap, uLight;
static C3D_Mtx projQ, projBig;
static C3D_AttrInfo attrQ, attrS;
static C3D_Tex texGame, texBorder, texText, texBig;
static uint16_t *linBorder, *linText;
static int borderReady, borderDirty, textDirty, busyN, framesBegun;
static void *gamePending;
/* Copies into textures happen inside a frame, after C3D_FrameBegin (Fire Emblem Dual 3DS 0.32: outside one, citro3d's copy returns early on a real 3DS and the
   next non-blocking frame start finds the GPU busy, every frame). */
static void uploadPending(void) {
    if (textDirty) { GSPGPU_FlushDataCache(linText, 256 * 32 * 2); C3D_SyncDisplayTransfer((u32 *)linText, GX_BUFFER_DIM(256, 32), (u32 *)texText.data, GX_BUFFER_DIM(256, 32), TEX_565); textDirty = 0; }
    if (borderDirty) { GSPGPU_FlushDataCache(linBorder, 512 * 240 * 2); C3D_SyncDisplayTransfer((u32 *)linBorder, GX_BUFFER_DIM(512, 240), (u32 *)texBorder.data, GX_BUFFER_DIM(512, 256), TEX_565); borderDirty = 0; borderReady = 1; }
    if (gamePending) { C3D_SyncDisplayTransfer((u32 *)gamePending, GX_BUFFER_DIM(256, 160), (u32 *)texGame.data, GX_BUFFER_DIM(256, 256), TEX_565); gamePending = NULL; }
}
static bool frameBegin(void) {
    if (C3D_FrameBegin(C3D_FRAME_NONBLOCK)) { framesBegun++; return true; }
    busyN++;
    return false;
}
int tg_frames(void) { return framesBegun; }
static void envPlain(void) {
    C3D_TexEnv *env = C3D_GetTexEnv(0);
    C3D_TexEnvInit(env);
    C3D_TexEnvSrc(env, C3D_Both, GPU_TEXTURE0, GPU_PRIMARY_COLOR, GPU_PRIMARY_COLOR);
    C3D_TexEnvFunc(env, C3D_Both, GPU_REPLACE);
    for (int i = 1; i < 6; i++) C3D_TexEnvInit(C3D_GetTexEnv(i));
}
static void bindQuad(void) {
    C3D_BindProgram(&progQ);
    C3D_SetAttrInfo(&attrQ);
    envPlain();
    /* Units 1 and 2 stay as the 3D view left them: the combiner here doesn't read them. Never C3D_TexBind(n, NULL) for n > 0: citro3d reads the texture's format
       first, which is address 0xC, and a real 3DS faults there (0.1-alpha crashed on its first frame). Azahar reads unmapped memory as 0, so it ran there. */
    C3D_DepthTest(false, GPU_ALWAYS, GPU_WRITE_COLOR);
    C3D_DepthMap(true, -1.0f, 0.0f);
    C3D_CullFace(GPU_CULL_NONE);
    C3D_AlphaTest(false, GPU_ALWAYS, 0);
    C3D_AlphaBlend(GPU_BLEND_ADD, GPU_BLEND_ADD, GPU_ONE, GPU_ZERO, GPU_ONE, GPU_ZERO);
    C3D_FVUnifMtx4x4(GPU_VERTEX_SHADER, uProjQ, &projQ);
}
int tg_init(void) {
    if (!C3D_Init(C3D_DEFAULT_CMDBUF_SIZE * 2)) return 0;
    if (!C3D_TexInitVRAM(&texBig, 512, 512, GPU_RGB565)) return 0;      /* the biggest first, before small ones break up the video memory's banks */
    targetL = C3D_RenderTargetCreate(240, 400, GPU_RB_RGB8, GPU_RB_DEPTH24_STENCIL8);
    targetR = C3D_RenderTargetCreate(240, 400, GPU_RB_RGB8, GPU_RB_DEPTH24_STENCIL8);
    targetBig = C3D_RenderTargetCreateFromTex(&texBig, GPU_TEXFACE_2D, 0, -1);
    if (!targetL || !targetR || !targetBig) return 0;
    C3D_RenderTargetSetOutput(targetL, GFX_TOP, GFX_LEFT, OUT_SCREEN);
    C3D_RenderTargetSetOutput(targetR, GFX_TOP, GFX_RIGHT, OUT_SCREEN);
    if (!C3D_TexInitVRAM(&texGame, 256, 256, GPU_RGB565) || !C3D_TexInitVRAM(&texBorder, 512, 256, GPU_RGB565) || !C3D_TexInit(&texText, 256, 32, GPU_RGB565)) return 0;
    linBorder = (uint16_t *)linearAlloc(512 * 240 * 2);
    linText = (uint16_t *)linearAlloc(256 * 32 * 2);
    if (!linBorder || !linText) return 0;
    memset(linBorder, 0, 512 * 240 * 2); memset(linText, 0, 256 * 32 * 2);
    dvlbQ = DVLB_ParseFile((u32 *)quad_shbin, quad_shbin_size);
    shaderProgramInit(&progQ); shaderProgramSetVsh(&progQ, &dvlbQ->DVLE[0]);
    uProjQ = shaderInstanceGetUniformLocation(progQ.vertexShader, "projection");
    dvlbS = DVLB_ParseFile((u32 *)scene_shbin, scene_shbin_size);
    shaderProgramInit(&progS); shaderProgramSetVsh(&progS, &dvlbS->DVLE[0]);
    uMvp = shaderInstanceGetUniformLocation(progS.vertexShader, "mvp");
    uKmap = shaderInstanceGetUniformLocation(progS.vertexShader, "kmap");
    uLight = shaderInstanceGetUniformLocation(progS.vertexShader, "light");
    AttrInfo_Init(&attrQ);
    AttrInfo_AddLoader(&attrQ, 0, GPU_FLOAT, 3);
    AttrInfo_AddLoader(&attrQ, 1, GPU_FLOAT, 2);
    AttrInfo_Init(&attrS);
    AttrInfo_AddLoader(&attrS, 0, GPU_FLOAT, 3);
    AttrInfo_AddLoader(&attrS, 1, GPU_FLOAT, 2);
    AttrInfo_AddLoader(&attrS, 2, GPU_FLOAT, 1);
    AttrInfo_AddLoader(&attrS, 3, GPU_FLOAT, 1);
    Mtx_OrthoTilt(&projQ, 0.0f, 400.0f, 240.0f, 0.0f, 0.0f, 1.0f, true);
    Mtx_Ortho(&projBig, 0.0f, 512.0f, 512.0f, 0.0f, 0.0f, 1.0f, true);
    C3D_TexSetFilter(&texGame, GPU_NEAREST, GPU_NEAREST); C3D_TexSetFilter(&texBig, GPU_LINEAR, GPU_LINEAR); C3D_TexSetWrap(&texBig, GPU_CLAMP_TO_EDGE, GPU_CLAMP_TO_EDGE);
    C3D_TexSetFilter(&texBorder, GPU_NEAREST, GPU_NEAREST);
    C3D_TexSetFilter(&texText, GPU_NEAREST, GPU_NEAREST);
    C3D_TexSetWrap(&texGame, GPU_CLAMP_TO_EDGE, GPU_CLAMP_TO_EDGE);
    C3D_TexSetWrap(&texBorder, GPU_CLAMP_TO_EDGE, GPU_CLAMP_TO_EDGE);
    C3D_TexSetWrap(&texText, GPU_CLAMP_TO_EDGE, GPU_CLAMP_TO_EDGE);
    return 1;
}
void tg_fini(void) {
    if (!targetL) return;
    C3D_TexDelete(&texGame); C3D_TexDelete(&texBorder); C3D_TexDelete(&texText); C3D_TexDelete(&texBig);
    shaderProgramFree(&progQ); DVLB_Free(dvlbQ); shaderProgramFree(&progS); DVLB_Free(dvlbS);
    linearFree(linBorder); linearFree(linText);
    C3D_RenderTargetDelete(targetL); C3D_RenderTargetDelete(targetR); C3D_RenderTargetDelete(targetBig);
    C3D_Fini();
    targetL = NULL;
}
void tg_border(const uint16_t *b400) {
    for (int y = 0; y < 240; y++) memcpy(linBorder + y * 512, b400 + y * 400, 400 * 2);
    borderDirty = 1;
}
void tg_game(void *lin256) { gamePending = lin256; }   /* the drawing core has flushed it already */
void tg_text(int row, const uint16_t *pixels, int w) {
    for (int y = 0; y < TG_TEXT_H; y++) memcpy(linText + (row * 16 + y) * 256, pixels + y * 256, (size_t)w * 2);
    textDirty = 1;
}
static void quad(const C3D_Tex *t, float x0, float y0, float x1, float y1, float u0, float v0, float u1, float v1) {
    float w = t->width, h = t->height;
    u0 /= w; u1 /= w; v0 /= h; v1 /= h;
    C3D_ImmDrawBegin(GPU_TRIANGLE_STRIP);
    C3D_ImmSendAttrib(x0, y0, 0.5f, 0.0f); C3D_ImmSendAttrib(u0, v0, 0.0f, 0.0f);
    C3D_ImmSendAttrib(x0, y1, 0.5f, 0.0f); C3D_ImmSendAttrib(u0, v1, 0.0f, 0.0f);
    C3D_ImmSendAttrib(x1, y0, 0.5f, 0.0f); C3D_ImmSendAttrib(u1, v0, 0.0f, 0.0f);
    C3D_ImmSendAttrib(x1, y1, 0.5f, 0.0f); C3D_ImmSendAttrib(u1, v1, 0.0f, 0.0f);
    C3D_ImmDrawEnd();
}
static void overlays(const TgFrame *f) {
    for (int i = 0; i < 2; i++) if (f->textW[i] > 0) {
        C3D_TexBind(0, &texText);
        quad(&texText, f->textX[i], f->textY[i], f->textX[i] + f->textW[i], f->textY[i] + TG_TEXT_H, 0, i * 16, f->textW[i], i * 16 + TG_TEXT_H);
    }
}
static void setStereo(bool on) { static bool now; if (on != now) { now = on; gfxSet3D(on); } }
int tg_present(const TgFrame *f) {
    if (!frameBegin()) return 0;
    uploadPending();
    setStereo(false);
    /* A GBA pixel is 1.5 of this screen's: taken one for one, every other one came out twice as wide as the next, and letters looked ragged (Aria of Sorrow Dual 3DS 0.1, on
       the console). So it's drawn at twice its size first, where each is two whole ones, and brought down between its neighbours: at 1.5 that is each one's exact share. */
    bool even = f->game && f->smooth && (f->w % 240 || f->h % 160);
    if (even) {
        C3D_FrameDrawOn(targetBig);
        bindQuad(); C3D_FVUnifMtx4x4(GPU_VERTEX_SHADER, uProjQ, &projBig);
        C3D_TexBind(0, &texGame); quad(&texGame, 0, 0, 480, 320, 0, 0, 240, 160);
    }
    C3D_RenderTargetClear(targetL, C3D_CLEAR_ALL, 0, 0);    /* RGB8: 0x00RRGGBB */
    C3D_FrameDrawOn(targetL);
    bindQuad();
    if (borderReady) { C3D_TexBind(0, &texBorder); quad(&texBorder, 0, 0, 400, 240, 0, 0, 400, 240); }
    if (f->game) {
        C3D_TexBind(0, even ? &texBig : &texGame);
        if (even) quad(&texBig, f->x, f->y, f->x + f->w, f->y + f->h, 0, 512, 480, 512 - 320);        /* drawn into, its rows run from the bottom */
        else quad(&texGame, f->x, f->y, f->x + f->w, f->y + f->h, 0, 0, 240, 160);
    }
    overlays(f);
    C3D_FrameEnd(GX_CMDLIST_FLUSH);
    return 1;
}

/* ------------------------------------------------------------------ textures the scene's thread writes itself, in the GPU's tiled order */
/* A texel's place in a texture: 8x8 tiles in rows, Z order inside a tile, and rows counted from the bottom, so v = y / height reads image row y
   (the same as a GX copy with FLIP_VERT, which the flat picture's upload uses). */
static uint8_t MT[64];                     /* (row in tile from the top) * 8 + x -> place in the tile */
static void mortonInit(void) {
    for (int j = 0; j < 8; j++) for (int i = 0; i < 8; i++) {
        int y = 7 - j, m = 0;
        for (int b = 0; b < 3; b++) m |= ((i >> b) & 1) << (b * 2) | ((y >> b) & 1) << (b * 2 + 1);
        MT[j * 8 + i] = (uint8_t)m;
    }
}
static inline uint16_t *tileAt(const C3D_Tex *t, int tx, int ty) { return (uint16_t *)t->data + ((((t->height >> 3) - 1 - ty) * (t->width >> 3)) + tx) * 64; }
static inline uint16_t px5551(const jbyte *p) { const uint8_t *b = (const uint8_t *)p; return (uint16_t)((b[0] >> 3) << 11 | (b[1] >> 3) << 6 | (b[2] >> 3) << 1 | (b[3] >> 7)); }
struct Dirty { size_t lo, hi; void add(const C3D_Tex *t, const uint16_t *tile) { size_t o = (size_t)((const uint8_t *)tile - (const uint8_t *)t->data); if (o < lo) lo = o; if (o + 128 > hi) hi = o + 128; }
               void flush(const C3D_Tex *t) { if (hi > lo) GSPGPU_FlushDataCache((uint8_t *)t->data + lo, hi - lo); lo = (size_t)-1; hi = 0; } };

/* A palette-index texture of Scene3D's (a layer's torus, BG3, the BG0 sheet) as RGBA5551. */
struct IdxTex {
    C3D_Tex tex; uint8_t *prev; uint16_t *banks; int W, H; Dirty d;
    bool init(int w, int h) {
        W = w; H = h; d.lo = (size_t)-1; d.hi = 0;
        prev = (uint8_t *)malloc((size_t)w * h); banks = (uint16_t *)calloc((size_t)(w / 8) * (h / 8), 2);
        if (!prev || !banks || !C3D_TexInit(&tex, w, h, GPU_RGBA5551)) return false;
        memset(prev, 0, (size_t)w * h); memset(tex.data, 0, (size_t)w * h * 2);
        GSPGPU_FlushDataCache(tex.data, (size_t)w * h * 2);
        C3D_TexSetFilter(&tex, GPU_NEAREST, GPU_NEAREST); C3D_TexSetWrap(&tex, GPU_REPEAT, GPU_REPEAT);
        return true;
    }
    void tile(const uint8_t *src, int tx, int ty, const uint16_t *lut) {
        const uint8_t *s = src + (ty * 8) * W + tx * 8;
        uint16_t *o = tileAt(&tex, tx, ty); unsigned m = 0;
        for (int j = 0; j < 8; j++, s += W) for (int i = 0; i < 8; i++) { unsigned v = s[i]; o[MT[j * 8 + i]] = lut[v]; if (v & 15) m |= 1u << (v >> 4); }
        banks[ty * (W / 8) + tx] = (uint16_t)m;
        d.add(&tex, o);
    }
    /* rows y0..y1 of the source: the tiles that differ from what was converted */
    int rows(const jbyte *srcj, int y0, int y1, const uint16_t *lut) {
        const uint8_t *src = (const uint8_t *)srcj; int n = 0;
        if (y0 < 0) y0 = 0;
        if (y1 > H) y1 = H;
        for (int ty = y0 >> 3; ty < (y1 + 7) >> 3; ty++) for (int tx = 0; tx < W / 8; tx++) {
            const uint32_t *a = (const uint32_t *)(src + ty * 8 * W + tx * 8), *b = (const uint32_t *)(prev + ty * 8 * W + tx * 8);
            bool same = true;
            for (int j = 0; j < 8 && same; j++, a += W / 4, b += W / 4) same = a[0] == b[0] && a[1] == b[1];
            if (same) continue;
            for (int j = 0; j < 8; j++) memcpy(prev + (ty * 8 + j) * W + tx * 8, src + (ty * 8 + j) * W + tx * 8, 8);
            tile(src, tx, ty, lut); n++;
        }
        return n;
    }
    /* the palette rows in `changed` have new colours: the tiles that use them */
    int rebank(unsigned changed, const uint16_t *lut) {
        int n = 0;
        for (int ty = 0; ty < H / 8; ty++) for (int tx = 0; tx < W / 8; tx++) if (banks[ty * (W / 8) + tx] & changed) { tile(prev, tx, ty, lut); n++; }
        return n;
    }
};
/* An RGBA picture of Scene3D's (the sprite atlas, the HUD, the gradient backdrop), three of each so the GPU never reads the one being written */
static void rgbaTex(C3D_Tex *t, const jbyte *rgba, int w, int rows, int stride) {
    for (int ty = 0; ty < (rows + 7) >> 3; ty++) for (int tx = 0; tx < w / 8; tx++) {
        uint16_t *o = tileAt(t, tx, ty);
        for (int j = 0; j < 8; j++) { const jbyte *s = rgba + ((ty * 8 + j) * stride + tx * 8) * 4; for (int i = 0; i < 8; i++, s += 4) o[MT[j * 8 + i]] = px5551(s); }
    }
    size_t bytes = (size_t)((rows + 7) >> 3) * (t->width >> 3) * 128;
    GSPGPU_FlushDataCache((uint8_t *)t->data + (size_t)t->width * t->height * 2 - bytes, bytes);
}

/* ------------------------------------------------------------------ the scene's thread. It owns the Scene3D; what it hands over is in linear memory, for the GPU */
#define SETS 3
#define MAX_DYN 32768
static Scene3D *S;
static Thread sceneThread;
static LightEvent evGo;
static LightLock linLock;
static volatile int running, stateT;     /* 0 free, 1 building, 2 result waiting */
static uint8_t *snap;
static IdxTex layerT[3], farT, sheetT;   /* layers: 0 BG2 (mid), 1 BG1 (main), 2 BG0 (fore) */
static C3D_Tex atlasT[SETS], hudT[SETS], skyT[SETS], lightT;
static float *dynLin[SETS];
static uint16_t lut[256], lutPrev[256];
static void *linAlloc(size_t n) { LightLock_Lock(&linLock); void *p = linearAlloc(n); LightLock_Unlock(&linLock); return p; }
static void linFree(void *p) { if (!p) return; LightLock_Lock(&linLock); linearFree(p); LightLock_Unlock(&linLock); }

struct In { float pitch, yaw, zoom, depth; int light; };
struct LayerOut { float *v; int n; };       /* n: corners, four a quad */
struct Out {
    int ok, camX, camY, sky, farOn, foreSlot, foreOn, midOn, sheetOn, nSheet, nTop, skyGrad, set, portrait, elevator;
    int nWall, fDeep, nDeep, fBehind, nBehind, fFront, nSprites;      /* Scene3D's sprite groups: painted on BG2's wall; behind BG2; behind BG0; in front. f..: where a group's fronts start */
    float foreSrc, foreDst, farSrc, farDst, midSrc, midDst, fadeR, fadeG, fadeB, fadeA, lightX, lightY, farScale, skyDim, farOx, farOy;
    float pitch, yaw, zoom, depth; int light;
    LayerOut lay[3];
    void *retire[3]; int nRetire;
    float buildMs, convMs; int tiles, area, room;
};
static In in;
static Out out;
/* each layer's chunks in view, joined: rebuilt when the set or any of them changes. Scene3D makes a quad of six vertices (0 1 2 0 2 3); here it goes to the GPU as its four
   corners and a list of indices, the same for every quad, so the two shared corners are worked out once: a third fewer vertices for the GPU, which is what slows big
   rooms, and less memory (0.7; 0.6-alpha sent all six). */
#define QBATCH 16384                       /* quads a draw: as many as 16-bit indices reach */
static uint16_t *quadIdx;
static bool isQuad(const float *v) { return !memcmp(v, v + 21, 28) && !memcmp(v + 14, v + 28, 28); }
struct Merge { std::vector<const void *> who; std::vector<int> ns; float *buf; int n; };
static Merge mg[3];
static int nextSet, initOk;

static void mergeLayer(int k, const Ref<Scene3D::Layer> &l, Out &o) {
    Merge &m = mg[k];
    bool same = l->on && (int)m.who.size() == l->active->size();
    int total = 0, odd = 0;                /* total: vertices as Scene3D has them */
    if (l->on) for (int i = 0; i < l->active->size(); i++) {
        const Ref<Scene3D::Chunk> &c = l->active->v[i];
        total += c->n;
        if (same && (m.who[i] != (const void *)c.b || m.ns[i] != c->n || c->upload)) same = false;
    }
    if (!l->on) total = 0;
    if (same && (total > 0) == (m.buf != NULL)) { o.lay[k].v = m.buf; o.lay[k].n = m.n; return; }
    if (m.buf) o.retire[o.nRetire++] = m.buf;
    m.buf = NULL; m.n = 0; m.who.clear(); m.ns.clear();
    if (total > 0) {
        for (int i = 0; i < l->active->size(); i++) { const Ref<Scene3D::Chunk> &c = l->active->v[i]; const float *v = c->v.p->data; for (int k = 0; k + 6 <= c->n; k += 6, v += 42) if (!isQuad(v)) odd++; }
        size_t room = (size_t)(total / 6 + odd) * 4 * 28;
        float *b = (float *)linAlloc(room);
        if (b) {
            float *p = b;
            for (int i = 0; i < l->active->size(); i++) {
                const Ref<Scene3D::Chunk> &c = l->active->v[i];
                const float *v = c->v.p->data;
                for (int k = 0; k + 6 <= c->n; k += 6, v += 42) {
                    if (isQuad(v)) { memcpy(p, v, 84); memcpy(p + 21, v + 35, 28); p += 28; continue; }
                    /* two triangles that aren't one quad (nothing makes any today): each as a quad with its last corner twice */
                    memcpy(p, v, 84); memcpy(p + 21, v + 14, 28); memcpy(p + 28, v + 21, 84); memcpy(p + 49, v + 35, 28); p += 56;
                }
                m.who.push_back((const void *)c.b); m.ns.push_back(c->n); c->upload = false;
            }
            GSPGPU_FlushDataCache(b, room);
            m.buf = b; m.n = (int)((p - b) / 7);
        }
    }
    o.lay[k].v = m.buf; o.lay[k].n = m.n;
}
/* The BG0 sheet comes as a few quads the size of the whole view. Where BG1 cuts it (kind 5), the cut is BG1's texture looked up at the pixel's place, and this GPU
   interpolates that place too coarsely over a triangle that big: a pixel's line of the sheet showed along BG1's edges (render_parity, Main Deck room 14). So the
   masked quads go to the GPU as cells of 64 room pixels. The same quads, the same texture coordinates: only cut smaller. */
#define SHEET_MAX 12000
static int splitSheet(const float *v, int n, float *o, int max) {
    int out = 0;
    for (int q = 0; q + 6 <= n; q += 6, v += 42) {
        if (v[6] < 4.5f) { if (out + 6 > max) break; memcpy(o + out * 7, v, 42 * 4); out += 6; continue; }
        /* corners as sheetRect lays them: 0 (x0, y1), 1 (x1, y1), 2 (x1, y0), 5 (x0, y0) */
        const float *a = v, *b = v + 7, *c = v + 35;
        float w = fabsf(b[0] - a[0]), h = fabsf(c[1] - a[1]);
        int cell = 64, nx, ny;
        for (;;) { nx = (int)ceilf(w / cell); ny = (int)ceilf(h / cell); if (nx < 1) nx = 1; if (ny < 1) ny = 1; if (out + nx * ny * 6 <= max || cell >= 4096) break; cell *= 2; }
        if (out + nx * ny * 6 > max) break;
        auto at = [&](float s, float t, float *p) { for (int k = 0; k < 7; k++) p[k] = a[k] + s * (b[k] - a[k]) + t * (c[k] - a[k]); };
        for (int j = 0; j < ny; j++) for (int i = 0; i < nx; i++) {
            float s0 = (float)i / nx, s1 = (float)(i + 1) / nx, t0 = (float)j / ny, t1 = (float)(j + 1) / ny;
            float *p = o + out * 7;
            at(s0, t0, p); at(s1, t0, p + 7); at(s1, t1, p + 14); at(s0, t0, p + 21); at(s1, t1, p + 28); at(s0, t1, p + 35);
            out += 6;
        }
    }
    return out;
}
/* The sprites' vertices, as many as fit. A set of buffers holds MAX_DYN, and a screen full of sprites can be more: then sides go before any front does, so nothing on
   screen is lost but a little thickness. The ends of the seven runs come back in e. */
static int copySprites(const Scene3D &s, float *d, int max, int e[7]) {
    const int end[7] = { s.nWall, s.fDeep, s.nDeep, s.fBehind, s.nBehind, s.fFront, s.nSprites };
    static const int CUT[7] = { 1, 3, 5, 2, 0, 4, 6 };
    int n[7], over = s.nSprites - max, at = 0, out = 0;
    for (int i = 0; i < 7; i++) { n[i] = end[i] - at; if (n[i] < 0) n[i] = 0; at += n[i]; }
    for (int i = 0; i < 7 && over > 0; i++) { int k = CUT[i], c = Math::min(n[k], (over + 5) / 6 * 6); n[k] -= c; over -= c; }
    at = 0;
    for (int i = 0; i < 7; i++) { memcpy(d + out * 7, s.dyn.p->data + at * 7, (size_t)n[i] * 28); out += n[i]; at = Math::max(at, end[i]); e[i] = out; }
    return out;
}
static void buildOne(void) {
    Scene3D &s = *S;
    u64 t0 = svcGetSystemTick();
    Arr<jbyte> a = Arr<jbyte>::wrap((jbyte *)snap, Scene3D::SNAP);
    s.setCamera(400, 240, in.pitch, in.yaw, in.zoom, in.depth);
    s.skyDim = in.light ? 0.3f : 1;
    Out o; memset(&o, 0, sizeof o);
    o.ok = s.build(a);
    u64 t1 = svcGetSystemTick();
    if (o.ok) {
        /* the palette: which of its 16 rows changed */
        unsigned changed = 0;
        if (s.palChanged) {
            for (int i = 0; i < 256; i++) { lut[i] = px5551(&s.pal[i * 4]); if (lut[i] != lutPrev[i]) changed |= 1u << (i >> 4); }
            memcpy(lutPrev, lut, sizeof lut);
            s.palChanged = false;
        }
        const Ref<Scene3D::Layer> L[3] = { s.mid, s.main, s.fore };
        int tiles = 0;
        for (int k = 0; k < 3; k++) {
            const Ref<Scene3D::Layer> &l = L[k];
            if (changed) tiles += layerT[k].rebank(changed, lut);
            int y0 = l->full ? 0 : l->y0, y1 = l->full ? Scene3D::TEX : Math::min(Scene3D::TEX, l->y1);
            if (y1 > y0) tiles += layerT[k].rows(l->tex.p->data, y0, y1, lut);
            l->full = false; l->y0 = Scene3D::TEX; l->y1 = -1;
            layerT[k].d.flush(&layerT[k].tex);
            l->freed->clear();
        }
        if (changed) { tiles += farT.rebank(changed, lut); tiles += sheetT.rebank(changed, lut); }
        if (s.farChanged) { tiles += farT.rows(s.farTex.p->data, 0, Scene3D::FAR_TEX, lut); s.farChanged = false; }
        if (s.sheetChanged) { tiles += sheetT.rows(s.sheetTex.p->data, 0, Scene3D::FAR_TEX, lut); s.sheetChanged = false; }
        farT.d.flush(&farT.tex); sheetT.d.flush(&sheetT.tex);
        o.tiles = tiles;
        for (int k = 0; k < 3; k++) mergeLayer(k, L[k], o);
        /* this frame's own things go in the next of three sets */
        int set = nextSet; nextSet = (nextSet + 1) % SETS; o.set = set;
        /* each set is brought up to date only when what it holds is out of date: a still HUD costs nothing */
        static int atlasVer, hudVer, skyVer, setAtlas[SETS] = { -1, -1, -1 }, setHud[SETS] = { -1, -1, -1 }, setSky[SETS] = { -1, -1, -1 }, atlasRows[SETS];
        if (s.atlasChanged) { atlasVer++; s.atlasChanged = false; }
        if (s.hudChanged) { hudVer++; s.hudChanged = false; }
        if (s.skyChanged) { skyVer++; s.skyChanged = false; }
        int rows = Math::min(s.atlasH, Scene3D::ATLAS);
        if (setAtlas[set] != atlasVer || atlasRows[set] < rows) { rgbaTex(&atlasT[set], s.atlas.p->data, Scene3D::ATLAS, rows, Scene3D::ATLAS); setAtlas[set] = atlasVer; atlasRows[set] = rows; }
        if (setHud[set] != hudVer) { rgbaTex(&hudT[set], s.hud.p->data, 256, 160, 256); setHud[set] = hudVer; }
        if (s.skyGrad && setSky[set] != skyVer) {
            static jbyte col[8 * 256 * 4];
            for (int y = 0; y < 256; y++) for (int x = 0; x < 8; x++) memcpy(&col[(y * 8 + x) * 4], &s.skyTex[y * 4], 4);
            rgbaTex(&skyT[set], col, 8, 256, 8);
            setSky[set] = skyVer;
        }
        int e[7], nsh = 0, nSheetOut = 0;
        float *d = dynLin[set];
        memcpy(d, s.farQuad.p->data, 6 * 28);
        int ns = copySprites(s, d + 6 * 7, MAX_DYN - 6 - SHEET_MAX, e);
        if (s.sheetOn) { nSheetOut = splitSheet(s.sheet.p->data, s.nSheet, d + (6 + ns) * 7, SHEET_MAX - s.nTop); memcpy(d + (6 + ns + nSheetOut) * 7, s.sheet.p->data + s.nSheet * 7, (size_t)s.nTop * 28); nsh = nSheetOut + s.nTop; }
        GSPGPU_FlushDataCache(d, (size_t)(6 + ns + nsh) * 28);
        o.camX = s.camX; o.camY = s.camY; o.sky = s.skyRgb; o.farOn = s.farOn; o.foreSlot = s.foreSlot; o.foreOn = s.fore->on; o.midOn = s.mid->on;
        o.sheetOn = s.sheetOn; o.nSheet = nSheetOut; o.nTop = s.sheetOn ? s.nTop : 0; o.skyGrad = s.skyGrad;
        o.nWall = e[0]; o.fDeep = e[1]; o.nDeep = e[2]; o.fBehind = e[3]; o.nBehind = e[4]; o.fFront = e[5]; o.nSprites = e[6];
        o.foreSrc = s.foreSrc; o.foreDst = s.foreDst; o.farSrc = s.farBlendSrc; o.farDst = s.farBlendDst; o.midSrc = s.midSrc; o.midDst = s.midDst;
        o.fadeR = s.fadeR; o.fadeG = s.fadeG; o.fadeB = s.fadeB; o.fadeA = s.fadeA; o.lightX = s.lightX; o.lightY = s.lightY; o.farScale = s.farScale; o.skyDim = s.skyDim;
        o.farOx = s.farOx; o.farOy = s.farOy;
    }
    o.portrait = s.portrait; o.elevator = s.elevator;
    o.pitch = in.pitch; o.yaw = in.yaw; o.zoom = in.zoom; o.depth = in.depth; o.light = in.light && !s.portrait && !s.elevator; o.area = s.area; o.room = s.room;
    u64 t2 = svcGetSystemTick();
    o.buildMs = (float)(t1 - t0) * 1000.0f / (float)SYSCLOCK_ARM11;
    o.convMs = (float)(t2 - t1) * 1000.0f / (float)SYSCLOCK_ARM11;
    out = o;
}
static void threadMain(void *) {
    while (running) {
        LightEvent_Wait(&evGo);
        LightEvent_Clear(&evGo);
        if (!running) break;
        buildOne();
        __atomic_store_n(&stateT, 2, __ATOMIC_RELEASE);
    }
}
int t3_init(const uint8_t *rom, size_t n) {
    mortonInit();
    LightLock_Init(&linLock);
    S = new Scene3D();
    S->outlineStrips = false;           // the fold without the outline pixel, and no strip for it at the back: Android's look less the strips. Thin slabs still get theirs (they have no fold)
    S->rom = Arr<jbyte>::wrap((jbyte *)rom, (int)n);
    snap = (uint8_t *)malloc(Scene3D::SNAP);
    if (!snap) return 0;
    for (int k = 0; k < 3; k++) if (!layerT[k].init(Scene3D::TEX, Scene3D::TEX)) return 0;
    if (!farT.init(Scene3D::FAR_TEX, Scene3D::FAR_TEX) || !sheetT.init(Scene3D::FAR_TEX, Scene3D::FAR_TEX)) return 0;
    for (int i = 0; i < SETS; i++) {
        if (!C3D_TexInit(&atlasT[i], Scene3D::ATLAS, Scene3D::ATLAS, GPU_RGBA5551) || !C3D_TexInit(&hudT[i], 256, 256, GPU_RGBA5551) || !C3D_TexInit(&skyT[i], 8, 256, GPU_RGBA5551)) return 0;
        C3D_Tex *ts[3] = { &atlasT[i], &hudT[i], &skyT[i] };
        for (C3D_Tex *t : ts) { memset(t->data, 0, t->size); GSPGPU_FlushDataCache(t->data, t->size); C3D_TexSetFilter(t, GPU_NEAREST, GPU_NEAREST); C3D_TexSetWrap(t, GPU_CLAMP_TO_EDGE, GPU_CLAMP_TO_EDGE); }
        dynLin[i] = (float *)linearAlloc(MAX_DYN * 28);
        if (!dynLin[i]) return 0;
    }
    if (!(quadIdx = (uint16_t *)linearAlloc(QBATCH * 6 * 2))) return 0;
    for (int q = 0; q < QBATCH; q++) { static const uint8_t C[6] = { 0, 1, 2, 0, 2, 3 }; for (int k = 0; k < 6; k++) quadIdx[q * 6 + k] = (uint16_t)(q * 4 + C[k]); }
    GSPGPU_FlushDataCache(quadIdx, QBATCH * 6 * 2);
    /* LIGHT ON SAMUS: Renderer3D's falloff, mix(1.15, 0.3, smoothstep(24, 160, distance)), halved (the combiner doubles it), over 360 room pixels. Made here, not from the game */
    if (!C3D_TexInit(&lightT, 64, 64, GPU_L8)) return 0;
    for (int y = 0; y < 64; y++) for (int x = 0; x < 64; x++) {
        float dx = (x + 0.5f) / 64 * 360 - 180, dy = (y + 0.5f) / 64 * 360 - 180, r = sqrtf(dx * dx + dy * dy), t = (r - 24) / 136;
        t = t < 0 ? 0 : t > 1 ? 1 : t; t = t * t * (3 - 2 * t);
        float f = (1.15f + (0.3f - 1.15f) * t) / 2;
        int m = 0; for (int b = 0; b < 3; b++) m |= ((x >> b) & 1) << (b * 2) | ((y >> b) & 1) << (b * 2 + 1);
        ((uint8_t *)lightT.data)[((y >> 3) * 8 + (x >> 3)) * 64 + m] = (uint8_t)(f * 255 + 0.5f);
    }
    GSPGPU_FlushDataCache(lightT.data, lightT.size);
    C3D_TexSetFilter(&lightT, GPU_LINEAR, GPU_LINEAR); C3D_TexSetWrap(&lightT, GPU_CLAMP_TO_EDGE, GPU_CLAMP_TO_EDGE);
    LightEvent_Init(&evGo, RESET_ONESHOT);
    initOk = 1;
    return 1;
}
/* The drawing thread goes first and the scene takes what's left (Fire Emblem Dual 3DS). Lowest priority: anything else on that core comes first. */
int t3_start(int preferCore2) {
    static int coreGot = -2;
    if (sceneThread) return coreGot;
    if (!initOk) return -1;                 /* t3_init failed part way: the scene would write into textures that aren't there */
    running = 1;
    if (preferCore2) { sceneThread = threadCreate(threadMain, NULL, 0x20000, 0x3F, 2, false); coreGot = 2; }
    if (!sceneThread) { APT_SetAppCpuTimeLimit(50); sceneThread = threadCreate(threadMain, NULL, 0x20000, 0x3F, 1, false); coreGot = 1; }
    if (!sceneThread) { sceneThread = threadCreate(threadMain, NULL, 0x20000, 0x3F, -1, false); coreGot = 0; }
    if (!sceneThread) { running = 0; coreGot = -1; }
    return coreGot;
}
void t3_fini(void) {
    if (!sceneThread) return;
    running = 0; LightEvent_Signal(&evGo);
    threadJoin(sceneThread, U64_MAX); threadFree(sceneThread); sceneThread = NULL;
}

/* ------------------------------------------------------------------ the camera, as Renderer3D */
static const float PRE[5][3] = { { 16, 0, 1 }, { 30, -24, 0.92f }, { -10, 18, 1.05f }, { 22, 0, 0.62f }, { 20, 30, 0.78f } };   /* tilt diorama low far hero */
static const float NEAR_Z = 40, FAR_Z = 3000, FOV = 32;
static float pitchC, yawC, zoomC; static int camReady;
static int mapRun, show3d, draws, fps3;
static Out cur; static int haveCur;
static struct { void *p; int at; } freeQ[48]; static int nFree;
static u64 fpsAt; static char statusLine[160];
void t3_reset(void) { mapRun = 0; show3d = 0; }
static const uint8_t *testDump;
void t3_test_dump(const uint8_t *d) { testDump = d; }
int t3_fps(void) { return show3d ? fps3 : 0; }
const char *t3_status(void) {
    snprintf(statusLine, sizeof statusLine, "3D %d fps, room %d-%d%s, build %.1f + %.1f ms, %d tiles, %d corners, GPU busy %d", fps3, cur.area, cur.room, cur.ok ? "" : " (flat)", cur.buildMs, cur.convMs, cur.tiles, cur.lay[0].n + cur.lay[1].n + cur.lay[2].n, busyN);
    busyN = 0;
    return statusLine;
}
static void freeOld(bool all) {
    int k = 0;
    for (int i = 0; i < nFree; i++) { if (all || framesBegun - freeQ[i].at >= 0) linFree(freeQ[i].p); else freeQ[k++] = freeQ[i]; }
    nFree = k;
}

int t3_step(int on, int cam, float zoom, float depth, int light, float dt) {
    if (!sceneThread) return 0;
    if (cam < 0 || cam > 4) cam = 0;
    if (__atomic_load_n(&stateT, __ATOMIC_ACQUIRE) == 2) {
        Out o = out;
        /* what the last result drew from can go once the GPU has finished the frames that may still read it */
        for (int i = 0; i < o.nRetire; i++) { if (nFree == 48) freeOld(true); freeQ[nFree].p = o.retire[i]; freeQ[nFree].at = framesBegun + 2; nFree++; }
        static int lastRoom = -1;
        if (o.ok && o.area * 256 + o.room != lastRoom) {     /* each room the 3D view takes up, for the log */
            char m[96]; snprintf(m, sizeof m, "3D: room %d-%d, build %.1f + %.1f ms, %d tiles, %d corners", o.area, o.room, o.buildMs, o.convMs, o.tiles, o.lay[0].n + o.lay[1].n + o.lay[2].n);
            app_log(m); lastRoom = o.area * 256 + o.room;
        }
        cur = o; haveCur = 1;
        mapRun = o.ok ? mapRun + 1 : 0;
        show3d = on && o.ok && (mapRun >= 3 || o.elevator || o.portrait);     /* the SA-X's scenes start at once, as Renderer3D's */
        __atomic_store_n(&stateT, 0, __ATOMIC_RELEASE);
    }
    freeOld(false);
    if (!on) { show3d = 0; mapRun = 0; return 0; }
    /* the preset, eased as Renderer3D eases it (0.14 a frame at 60) */
    float e = 1 - powf(1 - 0.14f, dt * 60);
    if (!camReady) { pitchC = PRE[cam][0]; yawC = PRE[cam][1]; zoomC = PRE[cam][2]; camReady = 1; }
    pitchC += (PRE[cam][0] - pitchC) * e; yawC += (PRE[cam][1] - yawC) * e; zoomC += (PRE[cam][2] - zoomC) * e;
    if (__atomic_load_n(&stateT, __ATOMIC_ACQUIRE) == 0 && testDump) {
        /* test builds: a driver dump (IWRAM | EWRAM | IO | PAL | VRAM | OAM, then the shown sprites' RAM) instead of the running game, so the picture can be compared with Renderer3D's */
        const uint8_t *d = testDump;
        memcpy(snap + Scene3D::IO, d + 0x48000, 0x60); memcpy(snap + Scene3D::PAL, d + 0x48400, 0x400); memcpy(snap + Scene3D::VRAM, d + 0x48800, 0x18000);
        memcpy(snap + Scene3D::OAM, d + 0x60800, 0x400); memcpy(snap + Scene3D::IW, d, Gba::SNAP_IW_LEN); memcpy(snap + Scene3D::TMAP, d + (Gba::TILEMAP_PTRS & 0x7FFF), 4);
        memcpy(snap + Scene3D::EW, d + 0x8000 + (Gba::SNAP_EW & 0x3FFFF), Gba::SNAP_EW_LEN); memcpy(snap + Scene3D::IW0, d + 0x60C00, Gba::SNAP_IW_LEN);
        in.pitch = pitchC; in.yaw = yawC; in.zoom = zoomC * zoom; in.depth = depth; in.light = light;
        __atomic_store_n(&stateT, 1, __ATOMIC_RELEASE);
        LightEvent_Signal(&evGo);
    }
    if (__atomic_load_n(&stateT, __ATOMIC_ACQUIRE) == 0) {
        /* one emulated frame, in Scene3D's snapshot layout (MainActivity.capture3d) */
        gba_read(0x04000000, snap + Scene3D::IO, 0x60);
        gba_read(0x05000000, snap + Scene3D::PAL, 0x400);
        gba_read(0x06000000, snap + Scene3D::VRAM, 0x18000);
        gba_read(0x07000000, snap + Scene3D::OAM, 0x400);
        gba_read(0x03000000, snap + Scene3D::IW, Gba::SNAP_IW_LEN);
        gba_read(Gba::TILEMAP_PTRS, snap + Scene3D::TMAP, 4);
        gba_read(Gba::SNAP_EW, snap + Scene3D::EW, Gba::SNAP_EW_LEN);
        gba_read_shown(snap + Scene3D::IW0, Gba::SNAP_IW_LEN);
        in.pitch = pitchC; in.yaw = yawC; in.zoom = zoomC * zoom; in.depth = depth; in.light = light;
        __atomic_store_n(&stateT, 1, __ATOMIC_RELEASE);
        LightEvent_Signal(&evGo);
    }
    return show3d;
}

/* ------------------------------------------------------------------ drawing, in Renderer3D.onDrawFrame's order */
static C3D_BufInfo bufs[8]; static int nBuf;
static void useBuf(float *p) { C3D_BufInfo *b = &bufs[nBuf++ % 8]; BufInfo_Init(b); BufInfo_Add(b, p, 28, 4, 0x3210); C3D_SetBufInfo(b); }
static void drawLayer(const LayerOut &l) {
    for (int q = 0, n = l.n / 4; q < n; q += QBATCH) { useBuf(l.v + (size_t)q * 28); C3D_DrawElements(GPU_TRIANGLES, (n - q < QBATCH ? n - q : QBATCH) * 6, C3D_UNSIGNED_SHORT, quadIdx); }
}
static inline u32 abgr(float r, float g, float b, float a) {
    auto c = [](float v) { int x = (int)(v * 255 + 0.5f); return (u32)(x < 0 ? 0 : x > 255 ? 255 : x); };
    return c(a) << 24 | c(b) << 16 | c(g) << 8 | c(r);
}
static bool fxLight, fxFade;
/* stages 2 and 3, the same for every mode: Renderer3D's fx(), the light and then the fade */
static void tevFx(void) {
    C3D_TexEnv *e = C3D_GetTexEnv(2); C3D_TexEnvInit(e);
    if (fxLight) { C3D_TexEnvSrc(e, C3D_RGB, GPU_PREVIOUS, GPU_TEXTURE2, GPU_PRIMARY_COLOR); C3D_TexEnvFunc(e, C3D_RGB, GPU_MODULATE); C3D_TexEnvScale(e, C3D_RGB, GPU_TEVSCALE_2); }
    e = C3D_GetTexEnv(3); C3D_TexEnvInit(e);
    if (fxFade) {
        C3D_TexEnvSrc(e, C3D_RGB, GPU_CONSTANT, GPU_PREVIOUS, GPU_CONSTANT);
        C3D_TexEnvOpRgb(e, GPU_TEVOP_RGB_SRC_COLOR, GPU_TEVOP_RGB_SRC_COLOR, GPU_TEVOP_RGB_SRC_ALPHA);
        C3D_TexEnvFunc(e, C3D_RGB, GPU_INTERPOLATE);
        C3D_TexEnvColor(e, abgr(cur.fadeR, cur.fadeG, cur.fadeB, cur.fadeA));
    }
    C3D_TexEnvInit(C3D_GetTexEnv(4)); C3D_TexEnvInit(C3D_GetTexEnv(5));
}
/* uMode 0: the palette terrain. A side face's clear pixels are the dark crevice, a front face's are cut out (the vertex flag says which) */
static void tevTerrain(void) {
    C3D_TexEnv *e = C3D_GetTexEnv(0); C3D_TexEnvInit(e);
    C3D_TexEnvSrc(e, C3D_RGB, GPU_TEXTURE0, GPU_CONSTANT, GPU_TEXTURE0);
    C3D_TexEnvOpRgb(e, GPU_TEVOP_RGB_SRC_COLOR, GPU_TEVOP_RGB_SRC_COLOR, GPU_TEVOP_RGB_SRC_ALPHA);
    C3D_TexEnvFunc(e, C3D_RGB, GPU_INTERPOLATE);
    C3D_TexEnvSrc(e, C3D_Alpha, GPU_TEXTURE0, GPU_PRIMARY_COLOR, GPU_PRIMARY_COLOR);
    C3D_TexEnvFunc(e, C3D_Alpha, GPU_ADD);
    C3D_TexEnvColor(e, abgr(0.035f, 0.035f, 0.055f, 1));
    e = C3D_GetTexEnv(1); C3D_TexEnvInit(e);
    C3D_TexEnvSrc(e, C3D_RGB, GPU_PREVIOUS, GPU_PRIMARY_COLOR, GPU_PRIMARY_COLOR);
    C3D_TexEnvFunc(e, C3D_RGB, GPU_MODULATE);
    C3D_TexEnvScale(e, C3D_RGB, GPU_TEVSCALE_2);
    tevFx();
    C3D_FVUnifSet(GPU_VERTEX_SHADER, uKmap, -1, 1, 0, 0);
}
/* uMode 1 (sprites, shaded) and 3 (BG0, BG3 and a see-through BG2, not shaded): cut out where clear, and where BG1 is in front when the vertex says so */
static void tevCut(bool shaded) {
    C3D_TexEnv *e = C3D_GetTexEnv(0); C3D_TexEnvInit(e);
    if (shaded) { C3D_TexEnvSrc(e, C3D_RGB, GPU_TEXTURE0, GPU_PRIMARY_COLOR, GPU_PRIMARY_COLOR); C3D_TexEnvFunc(e, C3D_RGB, GPU_MODULATE); C3D_TexEnvScale(e, C3D_RGB, GPU_TEVSCALE_2); }
    else { C3D_TexEnvSrc(e, C3D_RGB, GPU_TEXTURE0, GPU_PRIMARY_COLOR, GPU_PRIMARY_COLOR); C3D_TexEnvFunc(e, C3D_RGB, GPU_REPLACE); }
    C3D_TexEnvSrc(e, C3D_Alpha, GPU_TEXTURE1, GPU_PRIMARY_COLOR, GPU_PRIMARY_COLOR);
    C3D_TexEnvFunc(e, C3D_Alpha, GPU_MODULATE);
    e = C3D_GetTexEnv(1); C3D_TexEnvInit(e);
    C3D_TexEnvSrc(e, C3D_Alpha, GPU_TEXTURE0, GPU_PREVIOUS, GPU_PRIMARY_COLOR);
    C3D_TexEnvOpAlpha(e, GPU_TEVOP_A_SRC_ALPHA, GPU_TEVOP_A_ONE_MINUS_SRC_ALPHA, GPU_TEVOP_A_SRC_ALPHA);
    C3D_TexEnvFunc(e, C3D_Alpha, GPU_MODULATE);
    tevFx();
    C3D_FVUnifSet(GPU_VERTEX_SHADER, uKmap, 1, -4, 0, 0);
}
static void blendOff(void) { C3D_AlphaBlend(GPU_BLEND_ADD, GPU_BLEND_ADD, GPU_ONE, GPU_ZERO, GPU_ONE, GPU_ZERO); }
/* the GBA's blend: src x EVA + dst x EVB, as constants (Renderer3D's ONE, SRC_ALPHA with the colour premultiplied) */
static bool blendGba(float src, float dst) {
    if (!(dst > 0 || src < 1)) { blendOff(); return false; }
    C3D_BlendingColor(abgr(src, src, src, dst));
    C3D_AlphaBlend(GPU_BLEND_ADD, GPU_BLEND_ADD, GPU_CONSTANT_COLOR, GPU_CONSTANT_ALPHA, GPU_ONE, GPU_ZERO);
    return true;
}
static void lightAt(float x, float y, float k) { C3D_FVUnifSet(GPU_VERTEX_SHADER, uLight, x, y, 1.0f / (360.0f * k), 0); }
static float *dynNow;
static void spriteState(void) { C3D_TexBind(0, &atlasT[cur.set]); tevCut(true); useBuf(dynNow); }
/* One group of sprites, as Renderer3D.drawSprites: first..faces are their sides, faces..end their fronts in the game's order. The sides go in by depth, a hair further
   back (Android's polygon offset; here about an eighth of a room pixel, which is as fine as this GPU's depth goes) so a front just ahead of them wins. Then the fronts,
   each over the ones before whatever the depth says: they all sit within a unit of each other, 1/128 apart. They still write depth, for the next group's sides. */
static void drawSprites(int first, int faces, int end) {
    if (end <= first) return;
    spriteState();
    if (faces > first) {
        C3D_DepthMap(true, -0.5f, 0.5f - 3e-5f);
        C3D_DepthTest(true, GPU_GREATER, GPU_WRITE_ALL);
        C3D_DrawArrays(GPU_TRIANGLES, 6 + first, faces - first);
        C3D_DepthMap(true, -0.5f, 0.5f);
    }
    C3D_DepthTest(true, GPU_ALWAYS, GPU_WRITE_ALL);
    if (end > faces) C3D_DrawArrays(GPU_TRIANGLES, 6 + faces, end - faces);
}
static void drawSheet(int first, int n, GPU_TESTFUNC f) {
    if (n <= 0) return;
    C3D_TexBind(0, &sheetT.tex);
    tevCut(false);
    bool b = blendGba(cur.foreSrc, cur.foreDst);
    C3D_DepthTest(true, f, b || f == GPU_ALWAYS ? GPU_WRITE_COLOR : GPU_WRITE_ALL);
    useBuf(dynNow);
    C3D_DrawArrays(GPU_TRIANGLES, 6 + cur.nSprites + first, n);
    blendOff();
}
static void drawFore(GPU_TESTFUNC f) {
#ifdef DBG_NOFORE
    return;
#endif
    if (cur.sheetOn) { drawSheet(0, cur.nSheet, f); return; }
    if (!cur.foreOn || !cur.lay[2].n) return;
    C3D_TexBind(0, &layerT[2].tex);
    tevCut(false);
    bool b = blendGba(cur.foreSrc, cur.foreDst);
    C3D_DepthTest(true, f, b || f == GPU_ALWAYS ? GPU_WRITE_COLOR : GPU_WRITE_ALL);
    drawLayer(cur.lay[2]);
    blendOff();
}
static void drawEye(C3D_RenderTarget *t, const C3D_Mtx *mvp) {
    float dim = cur.skyDim, A = cur.fadeA;
    float r = ((cur.sky >> 16) & 255) / 255.0f * dim, g = ((cur.sky >> 8) & 255) / 255.0f * dim, b = (cur.sky & 255) / 255.0f * dim;
    r += (cur.fadeR - r) * A; g += (cur.fadeG - g) * A; b += (cur.fadeB - b) * A;
    /* The colour buffer is RGB8, and the clear fills it with the value's low three bytes: 0x00RRGGBB. 0xRRGGBBAA, as for RGBA8, made a black backdrop pure blue
       (seen as blue seams along walls; tests/ctr/render_parity.py, Main Deck room 14) */
    u32 c8 = abgr(r, g, b, 1);                 /* 0xAABBGGRR */
    C3D_RenderTargetClear(t, C3D_CLEAR_ALL, (c8 & 0xFF) << 16 | ((c8 >> 8) & 0xFF) << 8 | ((c8 >> 16) & 0xFF), 0);
    C3D_FrameDrawOn(t);
    if (cur.skyGrad) { bindQuad(); C3D_TexBind(0, &skyT[cur.set]); quad(&skyT[cur.set], 0, 0, 400, 240, 0, 0, 8, 160); }
    C3D_BindProgram(&progS);
    C3D_SetAttrInfo(&attrS);
    C3D_FVUnifMtx4x4(GPU_VERTEX_SHADER, uMvp, mvp);
    C3D_TexBind(1, &layerT[1].tex);          /* BG1, for the mask */
    C3D_TexBind(2, &lightT);
    C3D_CullFace(GPU_CULL_NONE);
    C3D_AlphaTest(true, GPU_GREATER, 0x7F);
    C3D_DepthMap(true, -0.5f, 0.0f);         /* the room in the back half of the depth range; sprites get the front half (Renderer3D clears depth between) */
    blendOff();
    dynNow = dynLin[cur.set];
    /* BG3, drawn bigger and further back: the light's place and reach with it */
    float lcx = cur.camX + 120.0f, lcy = -(cur.camY + 80.0f), fk = cur.farScale;
    lightAt(lcx + cur.farOx + (cur.lightX - lcx) * fk, lcy + cur.farOy + (cur.lightY - lcy) * fk, fk);   /* BG3 sits where the camera's middle line meets it */
    if (cur.farOn) {
        C3D_TexBind(0, &farT.tex);
        bool bl = cur.farDst > 0 || cur.farSrc < 1;
        if (bl) { tevCut(false); blendGba(cur.farSrc, cur.farDst); } else tevTerrain();
        C3D_DepthTest(true, GPU_GREATER, GPU_WRITE_ALL);
        useBuf(dynNow);
        C3D_DrawArrays(GPU_TRIANGLES, 0, 6);
        blendOff();
    }
    lightAt(cur.lightX, cur.lightY, 1);
    if (cur.foreSlot == 3) drawFore(GPU_GREATER);
    if (cur.nDeep > cur.nWall) {             /* the sprites the game keeps behind BG2: BG2 and BG1 paint over them. No depth at all, so sides then fronts in one draw */
        C3D_DepthTest(true, GPU_ALWAYS, GPU_WRITE_COLOR);
        spriteState();
        C3D_DrawArrays(GPU_TRIANGLES, 6 + cur.nWall, cur.nDeep - cur.nWall);
    }
#ifdef DBG_NOMID
    cur.midOn = 0;
#endif
    if (cur.midOn && cur.lay[0].n) {
        C3D_TexBind(0, &layerT[0].tex);
        bool bl = cur.midDst > 0 || cur.midSrc < 1;
        if (bl) { tevCut(false); blendGba(cur.midSrc, cur.midDst); } else tevTerrain();
        C3D_DepthTest(true, GPU_GREATER, bl ? GPU_WRITE_COLOR : GPU_WRITE_ALL);
        drawLayer(cur.lay[0]);
        blendOff();
    }
    if (cur.lay[1].n) {
        C3D_TexBind(0, &layerT[1].tex);
        tevTerrain();
        C3D_DepthTest(true, GPU_GREATER, GPU_WRITE_ALL);
        drawLayer(cur.lay[1]);
    }
    if (cur.nWall > 0) {                     /* the sprites painted on BG2's wall (the elevator rooms' numbers), on BG2's face: tested against the terrain so BG1 covers them */
        C3D_DepthTest(true, GPU_GREATER, GPU_WRITE_COLOR);
        spriteState();
        C3D_DrawArrays(GPU_TRIANGLES, 6, cur.nWall);
    }
    if (cur.sheetOn && cur.nTop > 0) drawSheet(cur.nSheet, cur.nTop, GPU_GREATER);   /* the water's top, in the walls' depth so they stand in it */
    /* sprites: their own depth, in front of the room's, so they stay in front of the terrain as the 2D picture has them. BG0 between the ones behind it and in front */
    C3D_DepthMap(true, -0.5f, 0.5f);
    drawSprites(cur.nDeep, cur.fBehind, cur.nBehind);
    if (cur.foreSlot == 1) drawFore(GPU_ALWAYS);
    drawSprites(cur.nBehind, cur.fFront, cur.nSprites);
    /* the HUD, flat, where the flat picture would be */
    bindQuad();
    C3D_AlphaTest(true, GPU_GREATER, 0x7F);
    C3D_TexBind(0, &hudT[cur.set]);
    quad(&hudT[cur.set], 20, 0, 380, 240, 0, 0, 240, 160);
    C3D_AlphaTest(false, GPU_ALWAYS, 0);
}
/* FRAME (Android's "Frame the 3:2 picture", GameView.drawOverlay): the flat picture's borders over the 3D view, everywhere but where the picture would be */
static void frameSides(const TgFrame *f) {
    if (!f->frame3d || !borderReady || f->w <= 0) return;
    C3D_TexBind(0, &texBorder);
    float x0 = f->x, y0 = f->y, x1 = f->x + f->w, y1 = f->y + f->h;
    if (x0 > 0) quad(&texBorder, 0, 0, x0, 240, 0, 0, x0, 240);
    if (x1 < 400) quad(&texBorder, x1, 0, 400, 240, x1, 0, 400, 240);
    if (y0 > 0) quad(&texBorder, x0, 0, x1, y0, x0, 0, x1, y0);
    if (y1 < 240) quad(&texBorder, x0, y1, x1, 240, x0, y1, x1, 240);
}
int t3_draw(const TgFrame *over) {
    if (!haveCur || !cur.ok) return 0;
    if (!frameBegin()) return 0;
    uploadPending();
    fxLight = cur.light != 0; fxFade = cur.fadeA > 0;
    /* Renderer3D.mvp, with the depth scale on z. The SA-X's cutaway portrait is a picture of its own: hardly turned, in one place */
    float pitch = cur.pitch, yaw = cur.yaw, zoom = cur.zoom, cx = cur.camX + 120.0f, cy = -(cur.camY + 80.0f);
    if (cur.portrait) { pitch *= 0.24f; yaw *= 0.24f; zoom = 1.14f; cx = 120; cy = -80; }
    float asp = 400 / 240.0f, halfH = (80 > 120 / asp ? 80 : 120 / asp) / zoom, dist = halfH / tanf(FOV / 2 * (float)M_PI / 180) + 16;
    float p = pitch * (float)M_PI / 180, y = yaw * (float)M_PI / 180;
    C3D_FVec eye = FVec3_New(cx + dist * sinf(y) * cosf(p), cy + dist * sinf(p), dist * cosf(y) * cosf(p));
    C3D_Mtx view, proj, mvp;
    Mtx_LookAt(&view, eye, FVec3_New(cx, cy, 0), FVec3_New(0, 1, 0), false);
    float slider = osGet3DSliderState();
    bool stereo = slider > 0.01f;
    setStereo(stereo);
    float iod = stereo ? slider * dist * 0.03f : 0;
    Mtx_PerspStereoTilt(&proj, FOV * (float)M_PI / 180, asp, NEAR_Z, FAR_Z, -iod, dist, false);
    Mtx_Multiply(&mvp, &proj, &view); Mtx_Scale(&mvp, 1, 1, cur.depth);
    drawEye(targetL, &mvp);
    if (over) frameSides(over), overlays(over);
    if (stereo) {
        Mtx_PerspStereoTilt(&proj, FOV * (float)M_PI / 180, asp, NEAR_Z, FAR_Z, iod, dist, false);
        Mtx_Multiply(&mvp, &proj, &view); Mtx_Scale(&mvp, 1, 1, cur.depth);
        drawEye(targetR, &mvp);
        if (over) frameSides(over), overlays(over);
    }
    C3D_FrameEnd(GX_CMDLIST_FLUSH);
    draws++;
    if (!fpsAt) fpsAt = osGetTime();
    if (osGetTime() - fpsAt >= 1000) { fps3 = draws; draws = 0; fpsAt = osGetTime(); }
    return 1;
}
