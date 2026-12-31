package com.jack.fusiondual;

/** Sizes for the SINGLE SCREEN layout (after Shantae Dual 0.42), without Android parts so tests/paneltest.py can run them on a desktop JVM. */
final class PanelGeom {
    private PanelGeom() {}

    /** The panel: 4:3 at the screen's full height (3/4 of a 16:9 screen), always leaving some of the game showing. */
    static int width(int W, int H) {
        int cap = W > H ? W * 3 / 4 : W * 7 / 8;
        return Math.min(Math.round(H * 4f / 3f), cap);
    }
    /** The mission report's small box, once it's signed and saved (0.32, the Dual Playbook's "Single screen: the end card shrinks after it's
     *  signed"; as Wario Land 2 Dual): 4:3, 30% of the screen's height and at most a third of its width. */
    static int compactH(int W, int H) { return Math.min(Math.round(H * 0.3f), Math.round(W / 3f * 3f / 4f)); }
    static int compactW(int W, int H) { return Math.round(compactH(W, H) * 4f / 3f); }

    /** Where the signing field goes (0.32, the Dual Playbook's "Tap to sign"), as left, top, right, bottom: the whole window. On a window
     *  spanned over a hinge, the screen the Link page is on, never both: its own pane in a split, and in SINGLE SCREEN the right or the
     *  lower one, where the panel slides in. hinge and pane as the rectangle's four sides, null for none. */
    static int[] full(int W, int H, int[] hinge, int[] pane) {
        if (hinge == null) return new int[] { 0, 0, W, H };
        if (pane != null) return pane;
        return hinge[3] - hinge[1] >= hinge[2] - hinge[0] ? new int[] { hinge[2], 0, W, H } : new int[] { 0, hinge[3], W, H };
    }
    static int arrowW(int W, int H) { return Math.round(Math.min(W, H) * 26 / 320f); }
    static int arrowH(int W, int H) { return Math.round(Math.min(W, H) * 44 / 320f); }
}
