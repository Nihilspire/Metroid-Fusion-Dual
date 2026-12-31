// scene_counts rom list cam : how many vertices the 3DS draws for each dump in a list, with its own screen and camera (tilt or low) and no outline strips, as top3d.cpp sets the scene up.
// Compile it against scene3d_gen.h made from this Scene3D.java or an older one's (tests/ctr/scene_counts.sh), to see what a change costs the GPU.
#include <stdio.h>
#include <vector>
#include "scene3d_gen.h"
static std::vector<uint8_t> readAll(const char *p) { std::vector<uint8_t> b; FILE *f = fopen(p, "rb"); if (!f) return b; fseek(f, 0, SEEK_END); b.resize(ftell(f)); fseek(f, 0, SEEK_SET); if (fread(b.data(), 1, b.size(), f) != b.size()) b.clear(); fclose(f); return b; }
static int count(const Ref<Scene3D::Layer> &l) { int n = 0; if (l->on) for (auto &c : l->active->v) n += c->n; return n; }
int main(int argc, char **argv) {
    if (argc < 4) return 2;
    auto rom = readAll(argv[1]); bool low = !strcmp(argv[3], "low");
    FILE *f = fopen(argv[2], "r"); if (!f) return 2;
    char line[1024];
    while (fgets(line, sizeof line, f)) {
        line[strcspn(line, " \n")] = 0;
        auto d = readAll(line); if (d.size() < 0x60C00) continue;
        Scene3D *s = new Scene3D(); s->outlineStrips = false; s->rom = Arr<jbyte>::wrap((jbyte *)rom.data(), (int)rom.size());
        Arr<jbyte> a(Scene3D::SNAP); jbyte *o = a.p->data;
        memcpy(o + Scene3D::IO, &d[0x48000], 0x60); memcpy(o + Scene3D::PAL, &d[0x48400], 0x400); memcpy(o + Scene3D::VRAM, &d[0x48800], 0x18000); memcpy(o + Scene3D::OAM, &d[0x60800], 0x400);
        memcpy(o + Scene3D::IW, &d[0], Gba::SNAP_IW_LEN); memcpy(o + Scene3D::TMAP, &d[Gba::TILEMAP_PTRS & 0x7FFF], 4); memcpy(o + Scene3D::EW, &d[0x8000 + (Gba::SNAP_EW & 0x3FFFF)], Gba::SNAP_EW_LEN);
#ifndef OLD_SCENE
        memcpy(o + Scene3D::IW0, &d[d.size() >= 0x60C00 + (size_t)Gba::SNAP_IW_LEN ? 0x60C00 : 0], Gba::SNAP_IW_LEN);
#endif
        if (low) s->setCamera(400, 240, -10, 18, 1.05f, 1); else s->setCamera(400, 240, 16, 0, 1, 1);
        bool ok = s->build(a);
        printf("%s %d %d %d %d %d\n", line, ok ? 1 : 0, count(s->mid), count(s->main), count(s->fore), s->nSprites);
        delete s;
    }
    return 0;
}
