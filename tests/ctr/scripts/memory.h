/* Memory: the mid-game state with the 3D view up, walking, then a warp into a big room (Main Deck 53). The log's "heap in use" every few seconds (logMemory). */
#define TEST_STATE "sdmc:/3ds/fusion-dual/x.st"
#define TEST_PREFS pf.view3d = 1; pf.cam = 0; pf.stats = 1;
#define TEST_SCRIPT \
    { 300, 400, 1 << 6, -1, 0, 0, 0, 0, 0 }, \
    { 800, 1, 0, -1, 0, 0, 5, 0, 53 }, \
    { 1100, 400, 1 << 7, -1, 0, 0, 0, 0, 0 }
#define TEST_QUIT 1800
