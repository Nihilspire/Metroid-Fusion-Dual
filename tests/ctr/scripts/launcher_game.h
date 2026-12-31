/* The launcher as a player sees it on a clean card (title capture, menu), then Start, the 3D view in the intro and the first room, the Low camera with the light, and
   the pause menu. For azahar_run.sh's check of unmapped memory accesses over all of it. act 10-15 are menu buttons (14 OK). */
#define TEST_LAUNCHER
#define TEST_PREFS pf.stats = 1; pf.view3d = 1;
#define TEST_SCRIPT \
    { 900, 1, 0, -1, 0, 0, 14, 0, 0 }, \
    { 1000, 600, 1 << 3, -1, 0, 0, 0, 0, 0 }, \
    { 1800, 1, 0, -1, 0, 0, 3, 1, 1 }, \
    { 2100, 1, 0, -1, 0, 0, 1, 0, 0 }, \
    { 2200, 1, 0, -1, 0, 0, 2, 0, 0 }
