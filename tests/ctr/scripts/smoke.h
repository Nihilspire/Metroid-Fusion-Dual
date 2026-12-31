/* As a player starts, on a clean SD card: the title capture, the launcher, Start (a new game: the intro), the pause menu, Save state > slot 1, back to the game.
   act 10-15 are menu buttons: 10 up, 11 down, 12 left, 13 right, 14 OK, 15 back. */
#define TEST_LAUNCHER
#define TEST_PREFS pf.stats = 1;
#define TEST_SCRIPT \
    { 900, 1, 0, -1, 0, 0, 14, 0, 0 }, \
    { 1500, 1, 0, -1, 0, 0, 1, 0, 0 }, \
    { 1560, 1, 0, -1, 0, 0, 11, 0, 0 }, \
    { 1600, 1, 0, -1, 0, 0, 14, 0, 0 }, \
    { 1680, 1, 0, -1, 0, 0, 14, 0, 0 }, \
    { 1760, 1, 0, -1, 0, 0, 15, 0, 0 }, \
    { 1800, 1, 0, -1, 0, 0, 15, 0, 0 }
