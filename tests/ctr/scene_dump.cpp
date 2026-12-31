// scene_dump rom dump.bin out.s3d [light] : the C++ made from Scene3D.java, on the desktop, writing exactly what tests/scene3d/SceneDump.java writes, so the two can be compared byte for byte.
// A dump: IWRAM | EWRAM | IO | PAL | VRAM | OAM (the driver's "dump"), then from 0.26 the RAM the shown sprites came from. Also:
// scene_dump rom --seq dump... runs one scene over many dumps, as the app does (SceneSeq.java);
// scene_dump rom --batch list shard shards prints a hash of the output for each dump in a list, as SceneBatch.java does, for scene_parity.sh.
#include <stdio.h>
#include <time.h>
#include <vector>
#include "scene3d_gen.h"
static std::vector<uint8_t> readAll(const char *p) { FILE *f = fopen(p, "rb"); if (!f) { perror(p); exit(2); } fseek(f, 0, SEEK_END); long n = ftell(f); fseek(f, 0, SEEK_SET); std::vector<uint8_t> b(n); if (fread(b.data(), 1, n, f) != (size_t)n) exit(2); fclose(f); return b; }
static double now() { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return t.tv_sec * 1e3 + t.tv_nsec / 1e6; }
static Arr<jbyte> snapOf(const std::vector<uint8_t> &d) {
    Arr<jbyte> s(Scene3D::SNAP);
    jbyte *o = s.p->data;
    memcpy(o + Scene3D::IO, &d[0x48000], 0x60);
    memcpy(o + Scene3D::PAL, &d[0x48400], 0x400);
    memcpy(o + Scene3D::VRAM, &d[0x48800], 0x18000);
    memcpy(o + Scene3D::OAM, &d[0x60800], 0x400);
    memcpy(o + Scene3D::IW, &d[0], Gba::SNAP_IW_LEN);
    memcpy(o + Scene3D::TMAP, &d[Gba::TILEMAP_PTRS & 0x7FFF], 4);
    memcpy(o + Scene3D::EW, &d[0x8000 + (Gba::SNAP_EW & 0x3FFFF)], Gba::SNAP_EW_LEN);
    memcpy(o + Scene3D::IW0, &d[d.size() >= 0x60C00 + (size_t)Gba::SNAP_IW_LEN ? 0x60C00 : 0], Gba::SNAP_IW_LEN);   /* as SceneDump.java */
    return s;
}
static int count(const Ref<Scene3D::Layer> &l) { int n = 0; for (auto &c : l->active->v) n += c->n; return n; }
struct Out { std::vector<uint8_t> b; void i(int v) { b.insert(b.end(), (uint8_t *)&v, (uint8_t *)&v + 4); } void f(float v) { b.insert(b.end(), (uint8_t *)&v, (uint8_t *)&v + 4); }
             void raw(const Arr<jbyte> &a) { b.insert(b.end(), (uint8_t *)a.p->data, (uint8_t *)a.p->data + a->length); } };
static int fbits(float v) { int r; memcpy(&r, &v, 4); return r; }
static void verts(Out &o, const Ref<Scene3D::Layer> &l) { for (auto &c : l->active->v) for (int i = 0; i < c->n * Scene3D::STRIDE; i++) o.f(c->v[i]); }
static void reachAll(Scene3D *s) {
    int box[4] = { 0, 0, 0, 0 };
    static const float P[5][3] = { { 16, 0, 1 }, { 30, -24, 0.92f }, { -10, 18, 1.05f }, { 22, 0, 0.62f }, { 20, 30, 0.78f } };   // Renderer3D.preset
    for (auto &p : P) { s->setCamera(960, 640, p[0], p[1], p[2], 1); Arr<int> r = s->reach(); for (int i = 0; i < 4; i++) box[i] = Math::max(box[i], r[i]); }
    s->setReach(box[0], box[1], box[2], box[3]);
    s->setCamera(960, 640, 16, 0, 1, 1); s->setReach(box[0], box[1], box[2], box[3]); s->farOx = s->farOy = 0;   /* as SceneDump.java */
}
static void output(Scene3D *s, Out &o) {
    int nm = count(s->main), nd = count(s->mid), nf = count(s->fore), nsh = s->sheetOn ? s->nSheet + s->nTop : 0;
    int h[30] = { nd, nm, nf, s->nSprites, s->mapped ? 1 : 0, s->camX, s->camY, s->skyRgb, s->farOn ? 1 : 0, s->foreSlot,
                  fbits(s->foreSrc), fbits(s->foreDst), fbits(s->farBlendSrc), fbits(s->farBlendDst),
                  fbits(s->fadeR), fbits(s->fadeA), s->area, s->room, s->roomW, s->roomH, s->nBehind, s->sheetOn ? s->nSheet : 0, s->sheetOn ? s->nTop : 0, s->skyGrad ? 1 : 0,
                  fbits(s->midSrc), fbits(s->midDst), s->nDeep, fbits(s->lightX), fbits(s->lightY), fbits(s->farScale) };
    o.b.reserve(9u << 20);
    for (int v : h) o.i(v);
    for (int i = 0; i < 6 * Scene3D::STRIDE; i++) o.f(s->farQuad[i]);
    verts(o, s->mid); verts(o, s->main); verts(o, s->fore);
    for (int i = 0; i < s->nSprites * Scene3D::STRIDE; i++) o.f(s->dyn[i]);
    for (int i = 0; i < nsh * Scene3D::STRIDE; i++) o.f(s->sheet[i]);
    o.raw(s->pal); o.raw(s->farTex); o.raw(s->mid->tex); o.raw(s->main->tex); o.raw(s->fore->tex); o.raw(s->atlas); o.raw(s->hud); o.raw(s->sheetTex); o.raw(s->skyTex);
    o.i(s->fDeep); o.i(s->fBehind); o.i(s->fFront); o.i(s->nWall);   /* 0.14 and 0.16, as SceneDump.java */
}
static Scene3D *newScene(const std::vector<uint8_t> &rom) {
    Scene3D *s = new Scene3D();
    if (getenv("NO_OUTLINE")) s->outlineStrips = false;   /* as the 3DS's top3d.cpp; SceneDump.java reads the same variable */
    s->rom = Arr<jbyte>::wrap((jbyte *)rom.data(), (int)rom.size());
    return s;
}
static int batch(const std::vector<uint8_t> &rom, const char *list, int shard, int shards) {
    FILE *f = fopen(list, "r"); if (!f) { perror(list); return 2; }
    char line[1024];
    for (int k = 0; fgets(line, sizeof line, f); k++) {
        if (k % shards != shard) continue;
        line[strcspn(line, "\n")] = 0;
        char *light = strchr(line, ' '); if (light) *light++ = 0;
        Scene3D *s = newScene(rom); if (light) s->skyDim = 0.3f;
        Arr<jbyte> d = snapOf(readAll(line));
        reachAll(s); s->build(d); s->build(d);
        Out o; output(s, o);
        uint64_t h = 0xcbf29ce484222325ull; for (uint8_t b : o.b) h = (h ^ b) * 0x100000001b3ull;
        printf("%s%s %016llx %d %d\n", line, light ? "+light" : "", (unsigned long long)h, count(s->mid) + count(s->main) + count(s->fore), s->nSprites); fflush(stdout);
        delete s;
    }
    fclose(f);
    return 0;
}
int main(int argc, char **argv) {
    if (argc < 4) { fprintf(stderr, "scene_dump rom dump out.s3d [light] | scene_dump rom --seq dump... | scene_dump rom --batch list shard shards\n"); return 2; }
    auto rom = readAll(argv[1]);
    if (!strcmp(argv[2], "--batch")) return batch(rom, argv[3], argc > 4 ? atoi(argv[4]) : 0, argc > 5 ? atoi(argv[5]) : 1);
    Scene3D *s = newScene(rom);
    if (!strcmp(argv[2], "--seq")) {          // one scene carried through many frames, as the app runs it
        reachAll(s);
        double worst = 0, sum = 0; int n = 0, mapped = 0;
        for (int k = 3; k < argc; k++) {
            Arr<jbyte> f = snapOf(readAll(argv[k]));
            double t0 = now(); bool ok = s->build(f); double t = now() - t0;
            sum += t; n++; if (t > worst) worst = t; mapped += ok;
            printf("%s mapped %d verts %d %d %d sprites %d %.2f ms\n", argv[k], ok, count(s->mid), count(s->main), count(s->fore), s->nSprites, t);
        }
        printf("frames %d mapped %d mean %.2f ms worst %.2f ms\n", n, mapped, sum / (n ? n : 1), worst);
        return 0;
    }
    if (argc > 4 && !strcmp(argv[4], "light")) s->skyDim = 0.3f;
    Arr<jbyte> f = snapOf(readAll(argv[2]));
    reachAll(s);
    double t0 = now();
    bool ok = s->build(f);
    double t1 = now();
    s->build(f);
    double t2 = now();
    Out o; output(s, o);
    FILE *fo = fopen(argv[3], "wb"); fwrite(o.b.data(), 1, o.b.size(), fo); fclose(fo);
    printf("mapped %d area %d room %d %dx%d cam %d,%d verts mid %d main %d fore %d (slot %d) sprites %d first %.1f ms next %.2f ms\n",
           ok, s->area, s->room, s->roomW, s->roomH, s->camX, s->camY, count(s->mid), count(s->main), count(s->fore), s->foreSlot, s->nSprites, t1 - t0, t2 - t1);
    return 0;
}
