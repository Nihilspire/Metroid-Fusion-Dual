/* Room changes with the 3D view up the whole way, one renderer carried through (the playbook's lesson from Fusion Dual 0.4 and 0.7: what a door leaves behind).
   From the mid-game state: the playtest warp (the game's own door load, as MainActivity.devAction) into Sector 1 and walk right, into Sector 4 (water) and walk left,
   back to the Main Deck. The log names each room the 3D view takes up. act 5: warp to area a, room b. */
#define TEST_STATE "sdmc:/3ds/fusion-dual/x.st"
#define TEST_PREFS pf.view3d = 1; pf.cam = 0; pf.stats = 1; pf.light3d = 0;
#define TEST_SCRIPT \
    { 200, 1, 0, -1, 0, 0, 5, 1, 2 }, \
    { 500, 700, 1 << 7, -1, 0, 0, 0, 0, 0 }, \
    { 1300, 1, 0, -1, 0, 0, 5, 4, 2 }, \
    { 1600, 700, 1 << 6, -1, 0, 0, 0, 0, 0 }, \
    { 2400, 1, 0, -1, 0, 0, 5, 0, 0 }, \
    { 2700, 500, 1 << 7, -1, 0, 0, 0, 0, 0 }
