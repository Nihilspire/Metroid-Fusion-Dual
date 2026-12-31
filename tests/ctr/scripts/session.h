/* A session's saves: the mid-game state, FF by its tab and off again, the STATUS tab, the pause menu, Save state > slot 1, quit to the launcher (which writes the last
   place), then Continue from it, and out. act 1 pause, 10-15 menu buttons. */
#define TEST_STATE "sdmc:/3ds/fusion-dual/x.st"
#define TEST_PREFS pf.view3d = 1; pf.cam = 0; pf.stats = 1;
#define TEST_SCRIPT \
    { 300, 2, 0, 309, 232, 0, 0, 0, 0 }, { 500, 2, 0, 309, 232, 0, 0, 0, 0 }, { 600, 2, 0, 200, 232, 0, 0, 0, 0 }, \
    { 900, 1, 0, -1, 0, 0, 1, 0, 0 }, { 920, 1, 0, -1, 0, 0, 11, 0, 0 }, { 930, 1, 0, -1, 0, 0, 14, 0, 0 }, { 960, 1, 0, -1, 0, 0, 14, 0, 0 }, \
    { 1100, 1, 0, -1, 0, 0, 15, 0, 0 }, { 1110, 1, 0, -1, 0, 0, 11, 0, 0 }, { 1120, 1, 0, -1, 0, 0, 11, 0, 0 }, { 1130, 1, 0, -1, 0, 0, 14, 0, 0 }, \
    { 1400, 1, 0, -1, 0, 0, 14, 0, 0 }
#define TEST_QUIT 2200
