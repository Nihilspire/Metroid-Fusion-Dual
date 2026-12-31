/* The mid-game state (~/fusion-work/mid/play.st, as x.st), 3D on: stand, walk right, jump, the Low camera, back to Tilt with the light, then 3D off. */
#define TEST_STATE "sdmc:/3ds/fusion-dual/x.st"
#define TEST_PREFS pf.view3d = 1; pf.cam = 0; pf.stats = 1; pf.light3d = 0;
#define TEST_SCRIPT \
    { 300, 120, 1 << 7, -1, 0, 0, 0, 0, 0 }, \
    { 500, 20, 1 << 8, -1, 0, 0, 0, 0, 0 }, \
    { 700, 1, 0, -1, 0, 0, 3, 1, 0 }, \
    { 1100, 1, 0, -1, 0, 0, 3, 0, 1 }, \
    { 1500, 1, 0, -1, 0, 0, 4, 0, 0 }
