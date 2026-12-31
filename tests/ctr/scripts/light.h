/* The mid-game state, LIGHT ON SAMUS and FRAME on, the Low camera, then walking left through the room. */
#define TEST_STATE "sdmc:/3ds/fusion-dual/x.st"
#define TEST_PREFS pf.view3d = 1; pf.cam = 0; pf.stats = 1; pf.light3d = 1; pf.frame3d = 1;
#define TEST_SCRIPT \
    { 600, 1, 0, -1, 0, 0, 3, 1, 1 }, \
    { 900, 400, 1 << 6, -1, 0, 0, 0, 0, 0 }
