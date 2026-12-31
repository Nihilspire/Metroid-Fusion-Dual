/* The launcher left alone on a clean card: the title capture, then its theme recorded and played (musicTick), the GAMEPLAY and CONTROLLER BUTTONS pages while it plays,
   then Start, which stops it. The log says how long the recording is. act 10-15 are menu buttons: 10 up, 11 down, 12 left, 13 right, 14 OK, 15 back. */
#define TEST_LAUNCHER
#define TEST_PREFS pf.stats = 1; pf.view3d = 0;
#define TEST_SCRIPT \
    { 6000, 1, 0, -1, 0, 0, 11, 0, 0 }, { 6010, 1, 0, -1, 0, 0, 11, 0, 0 }, { 6020, 1, 0, -1, 0, 0, 14, 0, 0 }, \
    { 6030, 1, 0, -1, 0, 0, 11, 0, 0 }, { 6040, 1, 0, -1, 0, 0, 14, 0, 0 }, \
    { 6400, 1, 0, -1, 0, 0, 15, 0, 0 }, { 6410, 1, 0, -1, 0, 0, 11, 0, 0 }, { 6420, 1, 0, -1, 0, 0, 11, 0, 0 }, { 6430, 1, 0, -1, 0, 0, 14, 0, 0 }, \
    { 6800, 1, 0, -1, 0, 0, 15, 0, 0 }, { 6810, 1, 0, -1, 0, 0, 15, 0, 0 }, { 6820, 1, 0, -1, 0, 0, 10, 0, 0 }, { 6830, 1, 0, -1, 0, 0, 10, 0, 0 }, \
    { 6900, 1, 0, -1, 0, 0, 14, 0, 0 }
#define TEST_QUIT 7600
