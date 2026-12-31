/* Android's borders (BezelTheme, GameView.drawBezels): the mid-game state flat at 3:2, a warp to Sector 2 (vines) for a new theme, integer scale, then the
   3D view with FRAME on. act 6: integer a, FRAME b. act 4: 3D view a. act 5: warp to area a, room b. */
#define TEST_STATE "sdmc:/3ds/fusion-dual/x.st"
#define TEST_PREFS pf.view3d = 0; pf.stats = 0; pf.bezels = 1; pf.integer = 0; pf.frame3d = 0;
#define TEST_SCRIPT \
    { 700, 1, 0, -1, 0, 0, 5, 2, 2 }, \
    { 1400, 1, 0, -1, 0, 0, 6, 1, 0 }, \
    { 1800, 1, 0, -1, 0, 0, 6, 0, 1 }, \
    { 1801, 1, 0, -1, 0, 0, 4, 1, 0 }
