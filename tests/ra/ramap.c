/* tests/ra/ramap.c (0.12): RetroAchievements' GBA addresses (native/ra.c's byte_at) against the real core (gbacore.c
 * over the patched mGBA), with the ROM and driver states from ~/fusion-work. ra.c is included whole so its memory reader
 * can be called; rc_client itself is not started (tests/ra/jvm runs it over the network code). Fire Emblem Dual 0.43's
 * tests/ra/ramap.c, for RA's GBA map (rcheevos consoleinfo.c), which is what RetroArch's mGBA core gives it (libretro.c's
 * _setupMaps):
 *  - 0x000000-0x007FFF: IWRAM, 0x03000000 on;
 *  - 0x008000-0x047FFF: EWRAM, 0x02000000 on;
 *  - 0x048000-0x057FFF: the battery save, as much of it as RETRO_MEMORY_SAVE_RAM's size when _setupMaps runs, inside the
 *    first retro_run after a load (gbacore.c keeps the size then: gba_save_ram); RA's map stops at 64 KB of it. Metroid
 *    Fusion's cartridge has 32 KB of SRAM (SRAM_V112 in the ROM);
 *  - past what's mapped: none; read_memory stops at the first address with nothing behind it;
 *  - outside a frame everything there answers 0 (rc_client checks addresses as the set loads, on another thread).
 * The save's size: the first frame's, kept through state loads, as RetroArch keeps its maps until the next load. Built and
 * run by tests/ra/ramap.sh. */
#include "../../native/ra.c"

void gba_log(const char *m) { (void)m; }
size_t retro_get_memory_size(unsigned id);

static int fails, checks;
static void check(int ok, const char *what, const char *st)
{
    checks++;
    if (!ok) fails++;
    printf("%s %s (%s)\n", ok ? "PASS" : "FAIL", what, st);
}

static int load_state(const char *path)
{
    FILE *f = fopen(path, "rb");
    if (!f) return -1;
    fseek(f, 0, SEEK_END);
    long n = ftell(f);
    rewind(f);
    void *b = malloc(n);
    int ok = fread(b, 1, n, f) == (size_t)n;
    fclose(f);
    int r = ok ? gba_state_load(b, n) : -1;
    free(b);
    return r;
}

static int16_t snd[16384];

int main(int argc, char **argv)
{
    if (argc < 4) { fprintf(stderr, "ramap ROM SAVEDIR STATE...\n"); return 2; }
    gba_init(".", argv[2]);
    if (gba_load(argv[1])) { printf("FAIL the ROM didn't load\n"); return 1; }
    size_t n0 = 0;
    const uint8_t *s0 = gba_save_ram(&n0);
    size_t before = retro_get_memory_size(0 /* RETRO_MEMORY_SAVE_RAM */);
    check(!s0 && n0 == 0, "gba_save_ram: none before the first frame", "load");
    gba_run();
    size_t first = 0;
    const uint8_t *s1 = gba_save_ram(&first);
    char what[240];
    snprintf(what, sizeof what, "the save as RetroArch maps it: %zu bytes at the first frame (%zu before it), so RA's save "
             "region holds %zu", first, before, first < RA_SAVE_N ? first : (size_t)RA_SAVE_N);
    check(s1 && first > 0, what, "load");
    printf("SAVE_MAPPED %zu\n", first < RA_SAVE_N ? first : (size_t)RA_SAVE_N);   /* jvm.sh's testlib takes this */
    for (int i = 0; i < 60; i++) { gba_run(); gba_audio(snd, 16384); }
    size_t later = retro_get_memory_size(0);
    snprintf(what, sizeof what, "after 60 frames mGBA says %zu (the game has %s its save); RA keeps the first frame's",
             later, later == first ? "not changed" : "found");
    check(1, what, "load");

    for (int s = 3; s < argc; s++) {
        const char *st = strrchr(argv[s], '/') ? strrchr(argv[s], '/') + 1 : argv[s];
        if (!strncmp(st, "run", 3)) {   /* "runN": no state, N more frames from the start */
            for (int i = 0, k = atoi(st + 3); i < k; i++) { gba_run(); gba_audio(snd, 16384); }
        } else {
            if (load_state(argv[s]) != 1) { /* gba_state_load: 1 loaded */ check(0, "state loaded", argv[s]); continue; }
            for (int i = 0; i < 30; i++) { gba_run(); gba_audio(snd, 16384); }
        }
        size_t sn = 0;
        const uint8_t *sv = gba_save_ram(&sn);
        check(sv && sn == first, "the save's mapped size unchanged by a state load", st);
        if (!sv) continue;
        save_n = sn < RA_SAVE_N ? sn : RA_SAVE_N;   /* as fus_ra_frame */

        in_frame = 0;
        int zero = 1;
        for (uint32_t a = 0; a < RA_SAVE + save_n; a += 0x101) zero &= byte_at(a) == 0;
        check(zero && byte_at(RA_END) == -1 && byte_at(0x100000) == -1, "outside a frame: zeros; 0x058000 on: none", st);

        in_frame = 1;
        int iw = 1, ew = 1, sa = 1, past = 1;
        for (uint32_t a = 0; a < RA_EWRAM; a++) iw &= byte_at(a) == gba_peek(0x03000000u + a);
        for (uint32_t a = RA_EWRAM; a < RA_SAVE; a++) ew &= byte_at(a) == gba_peek(0x02000000u + (a - RA_EWRAM));
        for (uint32_t a = RA_SAVE; a < RA_SAVE + save_n; a++) sa &= byte_at(a) == sv[a - RA_SAVE];
        for (uint32_t a = RA_SAVE + save_n; a < RA_END + 0x100; a++) past &= byte_at(a) == -1;
        check(iw, "0x000000-0x007FFF: IWRAM (0x03000000)", st);
        check(ew, "0x008000-0x047FFF: EWRAM (0x02000000)", st);
        snprintf(what, sizeof what, "0x048000-0x%06X: the battery save; nothing from there on", (unsigned)(RA_SAVE + save_n - 1));
        check(sa && past, what, st);
        uint8_t buf[8];
        uint32_t got = read_memory(RA_SAVE + (uint32_t)save_n - 4, buf, 8, NULL), got2 = read_memory(RA_EWRAM - 2, buf, 4, NULL);
        check(got == 4 && got2 == 4, "read_memory stops where the save does, and runs on from IWRAM into EWRAM", st);
        /* the addresses tests/ra/mock's made-up set uses, as RA reads them in play (RAM-MAP.md): the in-game timer's
         * frames (gInGameTimer + 3), the area (gAreaID), the game mode (gMainGameMode), Samus's energy (gEquipment, u16)
         * and the minimap's visited flags (EWRAM 02034000) */
        snprintf(what, sizeof what, "timer frames 0x00013B=%d area 0x00002C=%d mode 0x000BDE=%d energy 0x001310=%d "
                 "minimap 0x03C000=%02X%02X%02X%02X save 0x048000=%02X %02X %02X %02X",
                 byte_at(0x13B), byte_at(0x2C), byte_at(0xBDE), byte_at(0x1310) | byte_at(0x1311) << 8,
                 byte_at(0x3C000), byte_at(0x3C001), byte_at(0x3C002), byte_at(0x3C003),
                 byte_at(RA_SAVE), byte_at(RA_SAVE + 1), byte_at(RA_SAVE + 2), byte_at(RA_SAVE + 3));
        check(byte_at(0x2C) == gba_peek(0x0300002C) && byte_at(0x3C000) == gba_peek(0x02034000) &&
              (byte_at(0x1310) | byte_at(0x1311) << 8) == (gba_peek(0x03001310) | gba_peek(0x03001311) << 8), what, st);
        in_frame = 0;
    }
    printf(fails ? "%d of %d FAILED\n" : "ALL PASS (%d checks)\n", fails ? fails : checks, checks);
    return fails != 0;
}
