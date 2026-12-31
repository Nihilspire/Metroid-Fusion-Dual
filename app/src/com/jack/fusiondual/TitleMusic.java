package com.jack.fusiondual;

import android.content.SharedPreferences;
import android.media.AudioAttributes;
import android.media.MediaPlayer;
import android.os.Handler;
import java.io.File;

/**
 * The launcher's menu music (Dual Playbook 05 "Launcher: menu music"): the game's own title theme, recorded from the player's ROM the first
 * time the launcher is up (native/titlemusic.c), kept in the app's private files, played on the launcher only. The same file in all seven GBA
 * Duals. Everything here is called on the UI thread, but for the recording itself.
 *
 * The recording never holds anything up: START, leaving the app or picking a ROM stops it, and it's made the next time the launcher is up.
 * One that fails isn't tried again by itself, nor is one that took the app down twice; Capture title again does.
 */
final class TitleMusic {
    /** Up by one when the recording changes: installed apps then record once more. */
    static final int VER = 1;
    static final int STOPPED = -3;
    private static final int GIVE_UP = 9, GAP_MS = 2000;

    /** What it needs from the app. */
    interface App {
        /** The ROM's CRC32, or 0 when it isn't one the app was made for. */
        long rom();
        /** The launcher is up and in front, and no game is starting. */
        boolean onLauncher();
        /** Nothing else on the launcher has the core: not the title's picture, not a save being checked. */
        boolean coreFree();
        /** Runs it on the emulation thread. */
        void run(Runnable job);
        /** There: records into out. Its length in ms; 0 or less: it failed; STOPPED: stop(true) came. */
        int record(File out);
        /** The flag the recording looks at every frame. */
        void stop(boolean on);
        /** state changed: the page reads Host.info again (and calls play). */
        void changed();
    }

    private final App app;
    private final File dir;
    private final SharedPreferences prefs;
    private final Handler ui;
    /** none, working, ready or failed, for Host.info. */
    volatile String state = "none";
    private long rom;
    private boolean working, stopping, more, closed;
    private MediaPlayer player;
    private boolean wanted, ended, gap;

    TitleMusic(App app, File dir, SharedPreferences prefs, Handler ui) { this.app = app; this.dir = dir; this.prefs = prefs; this.ui = ui; }

    File file() { return new File(dir, "music-" + VER + "-" + Long.toHexString(rom) + ".wav"); }
    private String tries() { return "musicTry" + VER + "-" + Long.toHexString(rom); }

    // ------------------------------------------------------------------ recording

    private final Runnable soon = new Runnable() { public void run() { ensure(false); } };
    /** In a moment, once whatever the launcher opened with (Skip launcher's start, the title's picture) has had its turn. */
    void soon() { ui.removeCallbacks(soon); if (!closed) ui.postDelayed(soon, 300); }

    /** Records it unless it's there; again: records it anyway (Capture title again). */
    void ensure(final boolean again) {
        if (closed) return;
        long now = app.rom();
        if (working) { if (now != rom) cancel(); if (stopping) more = true; return; }
        if (now != rom) { drop(); rom = now; state = "none"; }
        if (rom == 0) { become("none"); return; }
        final File out = file();
        if (out.exists() && !again) { become("ready"); return; }
        final int before = again ? 0 : prefs.getInt(tries(), 0);
        if (before >= 2) { become("failed"); return; }
        if (!app.onLauncher() || !app.coreFree()) return;
        drop();                                                  // a player keeps the file it opened: the old theme would play on
        prefs.edit().putInt(tries(), before + 1).commit();       // on disk first: if this takes the app down, it counts
        working = true; stopping = false;
        app.stop(false);
        become("working");
        app.run(new Runnable() { public void run() {
            final int ms = app.record(out);
            ui.post(new Runnable() { public void run() { recorded(ms, before, out); } });
        } });
    }

    private void recorded(int ms, int before, File out) {
        working = stopping = false;
        SharedPreferences.Editor ed = prefs.edit();
        if (ms > 0) {
            ed.remove(tries());
            File[] all = dir.listFiles();
            if (all != null) for (File f : all) if (f.getName().startsWith("music-") && !f.equals(out)) f.delete();
        } else ed.putInt(tries(), ms == STOPPED ? before : GIVE_UP);
        ed.apply();
        if (closed) return;
        become(out.exists() ? "ready" : ms == STOPPED ? "none" : "failed");
        if (more) { more = false; ensure(false); }
    }

    private void cancel() { stopping = true; app.stop(true); }

    /** The core for something else: a recording stops within a frame. Music that's on plays on. */
    void free() {
        ui.removeCallbacks(soon);
        more = false;
        if (working) cancel();
    }

    /** Silent, and the core free: a game starts, or the app leaves the front. */
    void stop() { free(); play(false); }

    void close() { stop(); closed = true; drop(); }

    private void become(String s) { if (!s.equals(state)) { state = s; app.changed(); } }

    // ------------------------------------------------------------------ playing: once through, two seconds, again

    private final Runnable next = new Runnable() { public void run() { gap = false; if (wanted) start(); } };
    private void again() { if (!gap) { gap = true; ui.postDelayed(next, GAP_MS); } }
    private void noGap() { gap = false; ui.removeCallbacks(next); }

    /** From the page's music(), which knows the setting and whether it can be seen. */
    void play(boolean on) {
        wanted = on && !closed && "ready".equals(state) && app.onLauncher();
        if (!wanted) {
            noGap();
            try { if (player != null && player.isPlaying()) player.pause(); } catch (IllegalStateException e) { drop(); }
        } else if (player == null || !ended) start();
        else again();
    }

    private void start() {
        try {
            if (player == null) {
                MediaPlayer p = player = new MediaPlayer();
                ended = false;
                p.setAudioAttributes(new AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_GAME).setContentType(AudioAttributes.CONTENT_TYPE_MUSIC).build());
                p.setDataSource(file().getAbsolutePath());
                p.setVolume(.6f, .6f);
                p.setOnCompletionListener(new MediaPlayer.OnCompletionListener() { public void onCompletion(MediaPlayer m) {
                    if (m != player) return;
                    ended = true;
                    if (wanted) again();
                } });
                p.setOnErrorListener(new MediaPlayer.OnErrorListener() { public boolean onError(MediaPlayer m, int what, int extra) {
                    if (m == player) drop();
                    return true;
                } });
                p.prepare();
            }
            if (ended) { ended = false; player.seekTo(0); }
            if (!player.isPlaying()) player.start();
        } catch (Exception e) { drop(); }                        // silent, and everything else works
    }

    private void drop() {
        noGap();
        MediaPlayer p = player; player = null; ended = false;
        if (p != null) p.release();
    }
}
