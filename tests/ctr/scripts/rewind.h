/* REWIND: the mid-game state, 3D on, walk right and jump, then REWIND held for 200 frames (back to where she stood), walk again, then the flat picture and REWIND's cost in
   the log ("rewind: states, KB, a state's bytes, us to take"). */
#define TEST_STATE "sdmc:/3ds/fusion-dual/x.st"
#define TEST_PREFS pf.view3d = 1; pf.cam = 0; pf.stats = 1; pf.rewind = 1;
#define TEST_REWIND 700
#define TEST_REWIND_END 900
#define TEST_SCRIPT \
    { 300, 200, 1 << 7, -1, 0, 0, 0, 0, 0 }, \
    { 550, 20, 1 << 8, -1, 0, 0, 0, 0, 0 }, \
    { 1000, 120, 1 << 6, -1, 0, 0, 0, 0, 0 }, \
    { 1200, 1, 0, -1, 0, 0, 4, 0, 0 }
#define TEST_QUIT 2000
