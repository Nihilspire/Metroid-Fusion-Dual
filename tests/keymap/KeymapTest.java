package com.jack.fusiondual;

import android.view.KeyEvent;

import java.util.Arrays;
import java.util.List;
import java.util.Random;

/** SETTINGS > CONTROLS > CONTROLLER BUTTONS (0.12): app/src/.../Keymap.java on the PC (keymap.sh compiles it against
 *  android.jar for KeyEvent's constants, which javac copies in, and runs it on the plain JVM). After Portrait of Ruin
 *  Dual's tests/keymap.
 *  The defaults are exactly 0.11's (its Binds.defaults(), read from the 0.11 source zip); 0.11's pref loads as it is;
 *  a used key swaps; a keyboard key leaves the pad key; BACK is never bound; anything unreadable gives the defaults;
 *  the combos (COMBO KEY L3: L1 save slot 1, L2 load slot 1, X rewind, R1 fast forward), their swaps, refusals and
 *  pref; and in 20000 random rebinds over every row no function loses its key (but by a swap with keyless REWIND),
 *  every combo keeps one, and the COMBO KEY never makes a combo. */
public class KeymapTest {
    static int fails = 0;

    static void check(boolean ok, String what) {
        if (!ok) { fails++; System.out.println("FAIL: " + what); }
    }

    /** 0.11's Binds.defaults(), as it was: keycode, function index. */
    static final int[][] OLD = {
            { KeyEvent.KEYCODE_DPAD_UP, 0 }, { KeyEvent.KEYCODE_DPAD_DOWN, 1 }, { KeyEvent.KEYCODE_DPAD_LEFT, 2 }, { KeyEvent.KEYCODE_DPAD_RIGHT, 3 },
            { KeyEvent.KEYCODE_BUTTON_A, 4 }, { KeyEvent.KEYCODE_BUTTON_B, 5 }, { KeyEvent.KEYCODE_BUTTON_X, 8 }, { KeyEvent.KEYCODE_BUTTON_Y, 9 },
            { KeyEvent.KEYCODE_BUTTON_SELECT, 6 }, { KeyEvent.KEYCODE_BUTTON_START, 7 }, { KeyEvent.KEYCODE_BUTTON_MODE, 10 }, { KeyEvent.KEYCODE_BUTTON_THUMBL, 11 },
            { KeyEvent.KEYCODE_BUTTON_L1, 17 }, { KeyEvent.KEYCODE_BUTTON_R1, 18 }, { KeyEvent.KEYCODE_A, 17 }, { KeyEvent.KEYCODE_S, 18 },
            { KeyEvent.KEYCODE_BUTTON_L2, 12 }, { KeyEvent.KEYCODE_BUTTON_R2, 13 }, { KeyEvent.KEYCODE_Z, 4 }, { KeyEvent.KEYCODE_X, 5 },
            { KeyEvent.KEYCODE_SHIFT_RIGHT, 6 }, { KeyEvent.KEYCODE_ENTER, 7 }, { KeyEvent.KEYCODE_ESCAPE, 10 }, { KeyEvent.KEYCODE_TAB, 11 },
            { KeyEvent.KEYCODE_F5, 12 }, { KeyEvent.KEYCODE_F7, 13 }, { KeyEvent.KEYCODE_F2, 14 }, { KeyEvent.KEYCODE_BUTTON_THUMBR, 14 },
            { KeyEvent.KEYCODE_PAGE_UP, 15 }, { KeyEvent.KEYCODE_PAGE_DOWN, 16 }, { KeyEvent.KEYCODE_F3, 19 }, { KeyEvent.KEYCODE_F4, 20 },
    };
    /** 0.11's Gba.BUTTON_NAMES, which 0.12 keeps and grows at the end */
    static final String[] OLD_NAMES = { "UP", "DOWN", "LEFT", "RIGHT", "B", "A", "SELECT", "START", "TURBO B", "TURBO A", "PAUSE MENU",
            "FAST FORWARD", "QUICK SAVE", "QUICK LOAD", "3D VIEW", "3D ZOOM +", "3D ZOOM -", "L", "R", "3D CAMERA", "LINK PANEL" };

    static String json(int[][] m) {
        StringBuilder b = new StringBuilder("{");
        for (int[] o : m) { if (b.length() > 1) b.append(','); b.append('"').append(o[0]).append("\":").append(o[1]); }
        return b.append('}').toString();
    }

    public static void main(String[] a) {
        Keymap k = new Keymap();

        // the defaults: 0.11's keys, nothing else; REWIND keyless
        for (int[] o : OLD) check(k.function(o[0]) == o[1], "default " + o[0] + " -> " + k.function(o[0]) + ", want " + o[1]);
        int n = 0;
        for (int f = 0; f < Keymap.COUNT; f++) n += k.keys(f).size();
        check(n == OLD.length, "default key count " + n + ", want " + OLD.length);
        check(k.function(KeyEvent.KEYCODE_BACK) == -1, "BACK bound by default");
        check(Gba.BUTTON_NAMES.length == Keymap.COUNT && Gba.BUTTON_BITS.length == Keymap.COUNT, "a name and a bit per function");
        for (int i = 0; i < OLD_NAMES.length; i++) check(OLD_NAMES[i].equals(Gba.BUTTON_NAMES[i]), "name " + i + " moved: " + Gba.BUTTON_NAMES[i]);
        check(Keymap.REWIND == 21 && Keymap.COUNT == 22 && k.keys(Keymap.REWIND).isEmpty() && "REWIND".equals(Gba.BUTTON_NAMES[21]), "REWIND keyless, index 21");
        for (int f = 0; f < Keymap.COUNT; f++) if (f != Keymap.REWIND) check(!k.keys(f).isEmpty(), "function " + Gba.BUTTON_NAMES[f] + " has no default key");
        // the game's buttons have GBA bits, the app's none (TURBO is Gba.special)
        for (int f = 0; f < Keymap.COUNT; f++) check(Keymap.gameButton(f) == (Gba.BUTTON_BITS[f] != 0), "game button " + f);
        check(Gba.special(Keymap.TURBO_B) == 1 && Gba.special(Keymap.TURBO_A) == 2 && Gba.special(Keymap.MENU) == 0, "turbo bits");

        // 0.11's pref (org.json's {"code":index}) loads as it was
        String old = json(OLD);
        Keymap k0 = new Keymap(); k0.load(old);
        check(k0.save().equals(new Keymap().save()), "0.11's pref loads as the defaults: " + k0.save());
        // 0.11 could bind BACK: dropped
        Keymap kb = new Keymap(); kb.load("{\"4\":10,\"96\":5}");
        check(kb.function(KeyEvent.KEYCODE_BACK) == -1 && kb.function(96) == Keymap.A, "BACK in an old pref dropped: " + kb.save());

        // an unused pad key replaces the function's pad key
        k.assign(KeyEvent.KEYCODE_BUTTON_C, Keymap.A);
        check(k.function(KeyEvent.KEYCODE_BUTTON_C) == Keymap.A && k.function(KeyEvent.KEYCODE_BUTTON_B) == -1 && k.function(KeyEvent.KEYCODE_X) == Keymap.A,
                "unused pad key replaces the pad key, the keyboard's X stays: " + k.keys(Keymap.A));
        // a used key swaps
        k.defaults();
        k.assign(KeyEvent.KEYCODE_BUTTON_A, Keymap.A);
        check(k.function(KeyEvent.KEYCODE_BUTTON_A) == Keymap.A && k.function(KeyEvent.KEYCODE_BUTTON_B) == Keymap.B, "used key swaps");
        // a keyboard key is added beside the pad key
        k.defaults();
        k.assign(KeyEvent.KEYCODE_Q, Keymap.MENU);
        check(k.keys(Keymap.MENU).containsAll(Arrays.asList(KeyEvent.KEYCODE_BUTTON_MODE, KeyEvent.KEYCODE_Q)) && k.function(KeyEvent.KEYCODE_ESCAPE) == -1,
                "keyboard key replaces the keyboard key, beside the pad key: " + k.keys(Keymap.MENU));
        // no-ops and refusals
        k.defaults();
        String before = k.save();
        k.assign(KeyEvent.KEYCODE_BUTTON_A, Keymap.B);
        k.assign(KeyEvent.KEYCODE_BACK, Keymap.A);
        k.assign(KeyEvent.KEYCODE_BUTTON_C, -1);
        k.assign(KeyEvent.KEYCODE_BUTTON_C, Keymap.COUNT);
        k.assign(0, Keymap.A);
        check(k.save().equals(before), "same key, BACK, bad index or key 0 changed the map");
        // the pref
        k.assign(KeyEvent.KEYCODE_BUTTON_A, Keymap.A);
        k.assign(KeyEvent.KEYCODE_F9, Keymap.REWIND);
        String s = k.save();
        Keymap k2 = new Keymap(); k2.load(s);
        check(k2.save().equals(s), "round trip: " + s + " / " + k2.save());
        String def = new Keymap().save();
        for (String bad : new String[] { "", null, "garbage", "{}", "{\"x\":1}", "{\"4\":4}", "[1,2]", "{:}" }) {
            Keymap k3 = new Keymap();
            k3.assign(KeyEvent.KEYCODE_BUTTON_C, Keymap.A);
            k3.load(bad);
            check(k3.save().equals(def), "load(" + bad + ") should give the defaults, gave " + k3.save());
        }
        // a later version's function (index past ours) dropped, not the whole pref
        Keymap k4 = new Keymap(); k4.load(old.substring(0, old.length() - 1) + ",\"61\":" + Keymap.COUNT + "}");
        check(k4.save().equals(def), "a later function dropped: " + k4.save());
        // an older map without the last functions: they get their default keys where free, not over the player's
        int[][] older = Arrays.copyOf(OLD, OLD.length - 1);           // no LINK PANEL (before 0.8)
        Keymap k5 = new Keymap(); k5.load(json(older));
        check(k5.save().equals(def), "older pref grows LINK PANEL on F4: " + k5.save());
        older[older.length - 1] = new int[] { KeyEvent.KEYCODE_F4, Keymap.A };   // and F4 the player's A, no 3D CAMERA
        Keymap k6 = new Keymap(); k6.load(json(older));
        check(k6.function(KeyEvent.KEYCODE_F4) == Keymap.A && k6.keys(Keymap.PANEL).isEmpty() && k6.function(KeyEvent.KEYCODE_F3) == Keymap.CAMERA,
                "a key the player bound stays theirs: " + k6.save());

        // the page's list
        k.defaults();
        String d = k.describe(Gba.BUTTON_NAMES, new Keymap.Namer() { public String name(int c) { return null; } });
        check(d.startsWith("[{\"name\":\"UP\",\"keys\":[\"D-PAD UP\"]},{\"name\":\"DOWN\""), "describe starts: " + d.substring(0, Math.min(80, d.length())));
        check(d.contains("{\"name\":\"B\",\"keys\":[\"B\",\"KEY Z\"]}"), "describe B (the pad's key first, then the keyboard's): " + d);
        check(d.contains("{\"name\":\"QUICK SAVE\",\"keys\":[\"L2\",\"F5\"]}"), "describe QUICK SAVE: " + d);
        check(d.split("\"name\"").length - 1 == Keymap.ROWS, "describe has every function and combo row");
        check(d.contains("{\"name\":\"REWIND\",\"keys\":[]},{\"name\":\"COMBO KEY\",\"head\":\"COMBOS\",\"keys\":[\"L3\"]}"), "describe: REWIND keyless, then the COMBO KEY under COMBOS: " + d);
        check(d.endsWith("{\"name\":\"SAVE SLOT 1\",\"keys\":[\"L3 & L1\"]},{\"name\":\"LOAD SLOT 1\",\"keys\":[\"L3 & L2\"]},"
                + "{\"name\":\"REWIND\",\"keys\":[\"L3 & X\"]},{\"name\":\"FAST FORWARD\",\"keys\":[\"L3 & R1\"]}]"), "describe: the combos as L3 & key: " + d);
        check(Keymap.quote("a\"b\\c\n").equals("\"a\\\"b\\\\c \""), "quote escapes");
        // a function given a key from one that had none: the other is left with none
        k.defaults();
        k.assign(KeyEvent.KEYCODE_BUTTON_THUMBR, Keymap.REWIND);
        check(k.function(KeyEvent.KEYCODE_BUTTON_THUMBR) == Keymap.REWIND && k.keys(Keymap.VIEW3D).equals(Arrays.asList(KeyEvent.KEYCODE_F2)),
                "R3 onto REWIND: 3D VIEW keeps F2 only: " + k.save());

        // ---- the combos
        k.defaults();
        check(k.comboKey() == KeyEvent.KEYCODE_BUTTON_THUMBL, "COMBO KEY L3 by default");
        check(k.comboOf(KeyEvent.KEYCODE_BUTTON_L1) == Keymap.C_SAVE1 && k.comboOf(KeyEvent.KEYCODE_BUTTON_L2) == Keymap.C_LOAD1
                && k.comboOf(KeyEvent.KEYCODE_BUTTON_R1) == Keymap.C_FAST && k.comboOf(KeyEvent.KEYCODE_BUTTON_Y) == Keymap.C_REWIND,
                "combo defaults L1 save, L2 load, R1 fast, X (Android's Y) rewind");
        check(k.comboOf(KeyEvent.KEYCODE_BUTTON_THUMBL) == -1 && k.comboOf(KeyEvent.KEYCODE_BUTTON_A) == -1, "no combo on L3 or A");
        check(Keymap.COMBO_KEY == Keymap.COUNT && Keymap.COMBO_FIRST == Keymap.COUNT + 1 && Keymap.ROWS == Keymap.COMBO_FIRST + Keymap.COMBO_NAMES.length, "row indices");
        check(k.assignRow(KeyEvent.KEYCODE_BUTTON_THUMBR, Keymap.COMBO_FIRST + Keymap.C_FAST), "assign R3 to the FAST combo");
        check(k.comboOf(KeyEvent.KEYCODE_BUTTON_THUMBR) == Keymap.C_FAST && k.comboOf(KeyEvent.KEYCODE_BUTTON_R1) == -1, "R3 makes FAST, R1 none: " + k.saveCombos());
        check(k.function(KeyEvent.KEYCODE_BUTTON_THUMBR) == Keymap.VIEW3D, "a combo leaves the key's own function alone");
        k.defaults();
        k.assignRow(KeyEvent.KEYCODE_BUTTON_R1, Keymap.COMBO_FIRST + Keymap.C_SAVE1);
        check(k.comboOf(KeyEvent.KEYCODE_BUTTON_R1) == Keymap.C_SAVE1 && k.comboOf(KeyEvent.KEYCODE_BUTTON_L1) == Keymap.C_FAST, "R1 onto SAVE SLOT 1 swaps with L1: " + k.saveCombos());
        k.defaults();
        check(k.assignRow(KeyEvent.KEYCODE_BUTTON_L1, Keymap.COMBO_KEY), "assign L1 as the COMBO KEY");
        check(k.comboKey() == KeyEvent.KEYCODE_BUTTON_L1 && k.comboOf(KeyEvent.KEYCODE_BUTTON_THUMBL) == Keymap.C_SAVE1 && k.comboOf(KeyEvent.KEYCODE_BUTTON_L1) == -1,
                "L1 the COMBO KEY, L3 saves slot 1: " + k.saveCombos());
        k.defaults();
        String cb = k.saveCombos(), kb2 = k.save();
        check(!k.assignRow(KeyEvent.KEYCODE_BUTTON_THUMBL, Keymap.COMBO_FIRST + Keymap.C_FAST), "the COMBO KEY refused as a combo's key");
        check(!k.assignRow(KeyEvent.KEYCODE_BACK, Keymap.COMBO_KEY) && !k.assignRow(KeyEvent.KEYCODE_BACK, Keymap.COMBO_FIRST) && !k.assignRow(0, Keymap.COMBO_KEY)
                && !k.assignRow(KeyEvent.KEYCODE_BUTTON_C, Keymap.ROWS) && !k.assignRow(KeyEvent.KEYCODE_BUTTON_C, -1), "BACK, key 0 and bad rows refused");
        check(k.saveCombos().equals(cb) && k.save().equals(kb2), "refusals changed nothing");
        // the combos' pref
        String cdef = k.saveCombos();
        check(cdef.equals(KeyEvent.KEYCODE_BUTTON_THUMBL + "|" + KeyEvent.KEYCODE_BUTTON_Y + ":2," + KeyEvent.KEYCODE_BUTTON_L1 + ":0,"
                + KeyEvent.KEYCODE_BUTTON_R1 + ":3," + KeyEvent.KEYCODE_BUTTON_L2 + ":1"), "combo pref: " + cdef);
        k.assignRow(KeyEvent.KEYCODE_BUTTON_SELECT, Keymap.COMBO_KEY);
        k.assignRow(KeyEvent.KEYCODE_BUTTON_THUMBR, Keymap.COMBO_FIRST + Keymap.C_LOAD1);
        String cs = k.saveCombos();
        Keymap kc = new Keymap(); kc.loadCombos(cs);
        check(kc.saveCombos().equals(cs), "combo round trip: " + cs + " / " + kc.saveCombos());
        kc.load(kc.save());
        check(kc.saveCombos().equals(cs), "load() keeps the combos");
        for (String bad : new String[] { "", null, "garbage", "4", "|", "x|1:0", "106|x:1", "4|96:0", "0|96:0" }) {
            Keymap k7 = new Keymap();
            k7.assignRow(KeyEvent.KEYCODE_BUTTON_SELECT, Keymap.COMBO_KEY);
            k7.loadCombos(bad);
            check(k7.saveCombos().equals(cdef), "loadCombos(" + bad + ") should give the defaults, gave " + k7.saveCombos());
        }
        Keymap k11 = new Keymap(); k11.loadCombos(cdef + ",99:" + Keymap.COMBO_NAMES.length);
        check(k11.saveCombos().equals(cdef), "a later combo dropped: " + k11.saveCombos());
        k11.assignRow(KeyEvent.KEYCODE_BUTTON_SELECT, Keymap.COMBO_KEY);
        k11.defaults();
        check(k11.saveCombos().equals(cdef), "defaults() resets the combos");

        // pad and keyboard
        check(Keymap.isPadKey(KeyEvent.KEYCODE_BUTTON_A) && Keymap.isPadKey(KeyEvent.KEYCODE_DPAD_UP) && Keymap.isPadKey(KeyEvent.KEYCODE_BUTTON_MODE)
                && Keymap.isPadKey(KeyEvent.KEYCODE_BUTTON_16), "pad keys");
        check(!Keymap.isPadKey(KeyEvent.KEYCODE_A) && !Keymap.isPadKey(KeyEvent.KEYCODE_ENTER) && !Keymap.isPadKey(KeyEvent.KEYCODE_ESCAPE)
                && !Keymap.isPadKey(KeyEvent.KEYCODE_BACK), "keyboard keys");

        // 20000 random rebinds over every row
        int[] pool = { 19, 20, 21, 22, 23, 96, 97, 98, 99, 100, 101, 102, 103, 104, 105, 106, 107, 108, 109, 110, 188, 189, 190,
                KeyEvent.KEYCODE_A, KeyEvent.KEYCODE_S, KeyEvent.KEYCODE_Z, KeyEvent.KEYCODE_X, KeyEvent.KEYCODE_ENTER,
                KeyEvent.KEYCODE_ESCAPE, KeyEvent.KEYCODE_SPACE, KeyEvent.KEYCODE_F5, KeyEvent.KEYCODE_BACK };
        Random r = new Random(12);
        Keymap kf = new Keymap();
        int bad = 0, refused = 0;
        for (int i = 0; i < 20000 && bad < 5; i++) {
            if (r.nextInt(500) == 0) { kf.load(kf.save()); kf.loadCombos(kf.saveCombos()); }
            int code = pool[r.nextInt(pool.length)], row = r.nextInt(Keymap.ROWS);
            boolean[] had = new boolean[Keymap.COUNT];
            for (int f = 0; f < Keymap.COUNT; f++) had[f] = !kf.keys(f).isEmpty();
            int prev = kf.function(code);
            boolean rowHad = row < Keymap.COUNT && had[row];
            if (!kf.assignRow(code, row)) refused++;
            for (int f = 0; f < Keymap.COUNT; f++)
                if (had[f] && kf.keys(f).isEmpty() && !(f == prev && row < Keymap.COUNT && !rowHad)) {
                    bad++; check(false, "step " + i + ": " + Gba.BUTTON_NAMES[f] + " lost its key: " + kf.save());
                }
            for (int c = 0; c < Keymap.COMBO_NAMES.length; c++)
                if (kf.comboKeys(c).isEmpty()) { bad++; check(false, "step " + i + ": combo " + Keymap.COMBO_NAMES[c] + " has no key: " + kf.saveCombos()); }
            boolean ckCombo = kf.comboOf(kf.comboKey()) != -1;
            for (int c = 0; c < Keymap.COMBO_NAMES.length; c++) ckCombo |= kf.comboKeys(c).contains(kf.comboKey());
            if (ckCombo) { bad++; check(false, "step " + i + ": the COMBO KEY makes a combo: " + kf.saveCombos()); }
            if (kf.function(KeyEvent.KEYCODE_BACK) != -1 || kf.comboKey() == KeyEvent.KEYCODE_BACK || kf.comboOf(KeyEvent.KEYCODE_BACK) != -1) {
                bad++; check(false, "step " + i + ": BACK bound");
            }
        }
        List<Integer> all = new java.util.ArrayList<Integer>();
        for (int f = 0; f < Keymap.COUNT; f++) all.addAll(kf.keys(f));
        System.out.println("after 20000 rebinds: " + all.size() + " keys over " + Keymap.COUNT + " functions, " + refused + " refused; combos " + kf.saveCombos());

        // the defaults' list for the menu page's test (buttonstest.py)
        if (a.length > 0) {
            try (java.io.FileWriter w = new java.io.FileWriter(a[0])) { w.write(new Keymap().describe(Gba.BUTTON_NAMES, null)); }
            catch (java.io.IOException e) { check(false, "write " + a[0]); }
        }
        System.out.println(fails == 0 ? "PASS" : fails + " FAILED");
        System.exit(fails == 0 ? 0 : 1);
    }
}
