package com.jack.fusiondual;

/** The 3D view's cameras (0.28): TILT and LOW for everyone, as on the 3DS; DIORAMA, FAR and HERO only while the playtest codes are
 *  unlocked (the Konami code on the launcher). A stored one of those three counts as TILT while they're locked, and is there again once
 *  they're unlocked. No Android parts, so tests/camtest.py runs it on a desktop JVM. menu.js's Camera row has the same two lists. */
final class CamPick {
    private CamPick() {}

    /** In the order the 3D CAMERA button and the menu step through them. */
    private static final String[] OPEN = { "tilt", "low" }, ALL = { "tilt", "diorama", "low", "far", "hero" };

    static String[] list(boolean dev) { return dev ? ALL : OPEN; }

    private static int at(String cam, boolean dev) {
        String[] l = list(dev);
        for (int i = 0; i < l.length; i++) if (l[i].equals(cam)) return i;
        return 0;
    }

    /** The camera to show for a stored pick: TILT for none, an unknown one or one that's locked. */
    static String pick(String stored, boolean dev) { return list(dev)[at(stored, dev)]; }

    /** The one after it, round to the first. */
    static String next(String stored, boolean dev) { String[] l = list(dev); return l[(at(stored, dev) + 1) % l.length]; }
}
