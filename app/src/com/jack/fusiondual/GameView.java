package com.jack.fusiondual;

import android.content.Context;
import android.graphics.Bitmap;
import android.graphics.BitmapShader;
import android.graphics.Canvas;
import android.graphics.Matrix;
import android.graphics.Paint;
import android.graphics.Rect;
import android.graphics.RectF;
import android.graphics.Shader;
import android.view.View;

/** Draws the GBA picture, plus area-themed borders in the space a 3:2 picture leaves on wider screens. */
final class GameView extends View {
    final Object lock = new Object();
    // 0.12: the emulation thread only hands over pixels (post). Bitmaps are written here on the UI thread, just before they're
    // drawn: Android's render thread reads a Bitmap on its own schedule, so writing one from the emulation thread could show
    // half a new frame. One picture per draw, oldest first, keeps the steps even (FrameQueue, from Shantae Dual).
    private final FrameQueue queue = new FrameQueue(Renderer3D.MAX_W * 160 * 2);
    private final Bitmap[] frames = new Bitmap[3];
    private int bmpIdx;
    Bitmap frame;                       // the picture drawn, under lock
    String aspect = "3:2";              // "3:2" (square pixels), "stretch"
    boolean bezels = true, hud = true, integer = false, showStats = false;
    MainActivity host;
    volatile BezelTheme theme;
    /** Overlay mode (3D view): borders only, drawn over the GL view with a hole where the picture is. */
    GameView source;
    volatile String osd = "";
    volatile long osdUntil;
    RomGfx gfx;

    private final Paint pix = new Paint(), fill = new Paint();
    private final Rect src = new Rect();
    final RectF dst = new RectF();
    private BezelTheme shaderFor;
    private BitmapShader shader;
    private final Matrix m = new Matrix();
    private int hudTick;
    private String hudArea = "", hudEnergy = "", hudMissiles = "", hudBombs = "", hudTime = "";
    private boolean hudInGame;

    GameView(Context c) {
        super(c);
        pix.setFilterBitmap(false);
        pix.setDither(false);
        setBackgroundColor(0xFF000000);
    }

    /** The last picture's size, for the borders over the GL view (0.26: 2D is wide in a room and 3:2 in a menu). */
    volatile int picW = 240, picH = 160;

    /** The emulation thread's new picture: px is w x h RGB565. */
    void post(java.nio.ByteBuffer px, int w, int h) {
        picW = w; picH = h;
        synchronized (lock) { queue.put(px, w, h); }
        postInvalidateOnAnimation();
    }
    void clearFrame() {
        synchronized (lock) { frame = null; queue.clear(); }
        postInvalidate();
    }
    /** Under lock, on the UI thread: the next picture into a bitmap the render thread isn't drawing from. */
    private void takePending() {
        FrameQueue.Slot q = queue.take();
        if (q == null) return;
        bmpIdx = (bmpIdx + 1) % 3;
        Bitmap b = frames[bmpIdx];
        if (b == null || b.getWidth() != q.w || b.getHeight() != q.h) b = frames[bmpIdx] = Bitmap.createBitmap(q.w, q.h, Bitmap.Config.RGB_565);
        q.pic.rewind(); b.copyPixelsFromBuffer(q.pic);
        frame = b;
        if (queue.waiting()) postInvalidateOnAnimation();
    }

    void layoutGame(int w, int h) {
        float W = getWidth(), H = getHeight();
        if (W <= 0 || H <= 0) return;
        if (aspect.equals("stretch")) { dst.set(0, 0, W, H); return; }
        float[] r = Renderer3D.fit(W, H, w, h, false, integer);
        dst.set(r[0], r[1], r[2], r[3]);
    }

    @Override protected void onDraw(Canvas c) {
        if (source != null) { drawOverlay(c); return; }
        Bitmap f;
        synchronized (lock) {
            takePending();
            f = frame;
            if (f == null) { c.drawColor(0xFF000000); return; }
            src.set(0, 0, f.getWidth(), f.getHeight());
            layoutGame(f.getWidth(), f.getHeight());
            float px = dst.height() / f.getHeight();
            drawBezels(c, px);
            c.drawBitmap(f, src, dst, pix);
        }
        drawStats(c);
        drawCard(c, this, dst.height() / 160f);
        drawOsd(c);
    }

    /** 3D mode, and 2D with effects (0.26): the same themed borders, cut out around the picture, so terrain the game is still loading at
     *  the screen edges stays hidden. Also carries the stats line and on-screen messages in 3D mode. */
    private void drawOverlay(Canvas c) {
        int w = source.picW, h = source.picH;
        layoutGame(w, h);
        float px = dst.height() / h;
        if (bezels) {
            c.save();
            if (android.os.Build.VERSION.SDK_INT >= 26) c.clipOutRect(dst);
            else c.clipRect(dst, android.graphics.Region.Op.DIFFERENCE);
            drawBezels(c, px);
            c.restore();
        }
        drawStats(c);
        source.drawCard(c, this, px);
        drawOsd(c);
        if (System.currentTimeMillis() < osdUntil) postInvalidateDelayed(100);
    }

    // RetroAchievements' cards (0.12; Dual Playbook 13, Fire Emblem Dual 0.43's): an unlock, the set loaded, offline and
    // back, one at a time for CARD_MS, at the foot of the picture (the game's energy, missiles and map are at the top): a
    // dark see-through card with a thin gold edge, the heading in cyan, the title in the OSD's yellow (two lines at most),
    // the description in white (three), in the pause screen's capitals (RomGfx; Ra.plain keeps RA's words to what it
    // draws). RA's badge, or the game's icon, at the card's left, 32 game pixels (RA's are 64), drawn smooth. Sizes in
    // game pixels; 232 of them wide at most. The queue lives in the game view; the 3D view's overlay (border3d, whose
    // source is the game view) draws the same card, since the game view is hidden then.
    static final long CARD_MS = 4500;
    private final java.util.ArrayDeque<String[]> cards = new java.util.ArrayDeque<String[]>();
    private String[] card;
    private long cardUntil;
    private final Paint cardFill = new Paint(), cardEdge = new Paint();
    { cardEdge.setStyle(Paint.Style.STROKE); }
    private Bitmap cardImg;
    private final RectF cardImgAt = new RectF();
    private final Paint cardImgPaint = new Paint(Paint.FILTER_BITMAP_FLAG | Paint.ANTI_ALIAS_FLAG);

    /** Any thread. At most 8 wait; more are dropped. image: a kept picture's path (Ra.imagePath), or null. */
    void showCard(String head, String title, String desc, String image) {
        synchronized (cards) {
            if (cards.size() < 8) cards.add(new String[] { Ra.plain(head), Ra.plain(title), Ra.plain(desc), image });
        }
        postInvalidate();
    }
    /** The card showing now (tests), or null. */
    String[] cardNow() { synchronized (cards) { return card != null && android.os.SystemClock.uptimeMillis() < cardUntil ? card : null; } }
    /** Leaving the game: cards still waiting aren't shown at the next one. */
    void dropCards() {
        synchronized (cards) { cards.clear(); card = null; cardUntil = 0; }
    }

    /** Words to lines at most maxW game pixels wide in the font's own widths (RomGfx.width; a longer word is cut), at
     *  most max lines, the last ending "..." if cut. */
    static java.util.List<String> wrapWidth(RomGfx g, String s, int maxW, int max) {
        java.util.List<String> out = new java.util.ArrayList<String>();
        String line = "";
        for (String w : s.trim().split(" ")) {
            if (w.isEmpty()) continue;
            while (g.width(w) > maxW) {   // a word wider than a line: as much as fits, then the rest
                if (!line.isEmpty()) { out.add(line); line = ""; }
                int n = 1;
                while (n < w.length() && g.width(w.substring(0, n + 1)) <= maxW) n++;
                out.add(w.substring(0, n));
                w = w.substring(n);
            }
            String t = line.isEmpty() ? w : line + " " + w;
            if (g.width(t) <= maxW) { line = t; continue; }
            out.add(line);
            line = w;
        }
        if (!line.isEmpty()) out.add(line);
        if (out.size() > max) {
            java.util.List<String> cut = new java.util.ArrayList<String>(out.subList(0, max));
            String last = cut.get(max - 1);
            while (!last.isEmpty() && g.width(last + "...") > maxW) last = last.substring(0, last.length() - 1);
            cut.set(max - 1, last.trim() + "...");
            return cut;
        }
        return out;
    }

    /** Draws this view's card on v (this view, or the 3D overlay), px being v's game pixel. */
    void drawCard(Canvas c, GameView v, float px) {
        long now = android.os.SystemClock.uptimeMillis();
        String[] k;
        Bitmap img;
        synchronized (cards) {
            if (card == null || now >= cardUntil) {
                card = cards.poll();
                if (cardImg != null) { cardImg.recycle(); cardImg = null; }
                if (card == null) return;
                cardUntil = now + CARD_MS;
                if (card[3] != null) {   // decoded once per card; a file that won't decode: no picture
                    try { cardImg = android.graphics.BitmapFactory.decodeFile(card[3]); } catch (Throwable e) { cardImg = null; }
                }
            }
            k = card;
            img = cardImg;
            v.postInvalidateDelayed(cardUntil - now + 20);   // gone (or the next one up) even while no frame comes
            if (gfx == null || !gfx.ready() || v.dst.height() <= 0 || px <= 0) return;
            float w = Math.min(v.getWidth() - 8 * px, 232 * px), pad = 5 * px, step = 8 * px;
            float is = img != null ? 32 * px : 0, gap = img != null ? 5 * px : 0;
            int tw = Math.max(40, (int) ((w - 2 * pad - is - gap) / px));
            java.util.List<String> head = wrapWidth(gfx, k[0], tw, 1), title = wrapWidth(gfx, k[1], tw, 2),
                    desc = wrapWidth(gfx, k[2], tw, 3);
            float th = (head.size() + title.size() + desc.size()) * step - 3 * px;
            float h = 2 * pad + Math.max(th, is);
            float left = (v.dst.left + v.dst.right) / 2f - w / 2f, top = v.dst.bottom - 4 * px - h;
            left = Math.max(4 * px, Math.min(left, v.getWidth() - 4 * px - w));
            top = Math.max(4 * px, top);
            cardFill.setColor(0xE0081028);
            c.drawRect(left, top, left + w, top + h, cardFill);
            cardEdge.setColor(0xFFF8C848);
            cardEdge.setStrokeWidth(Math.max(1f, px));
            c.drawRect(left + px / 2, top + px / 2, left + w - px / 2, top + h - px / 2, cardEdge);
            if (img != null) {
                cardImgAt.set(left + pad, top + pad, left + pad + is, top + pad + is);
                c.drawBitmap(img, null, cardImgAt, cardImgPaint);
            }
            float x = left + pad + is + gap, y = top + pad;   // RomGfx.text draws a glyph's 5 rows from y
            for (String s : head) { gfx.text(c, s, x, y, px, 0xFF58D8F8); y += step; }
            for (String s : title) { gfx.text(c, s, x, y, px, 0xFFF8E038); y += step; }
            for (String s : desc) { gfx.text(c, s, x, y, px, 0xFFF8F8F8); y += step; }
        }
    }

    private void drawStats(Canvas c) {
        if (showStats && host != null && host.emu != null) {
            float spx = Math.max(1, getHeight() / 200f);
            fill.setColor(0xB0000000);
            String st = host.emu.stats;
            c.drawRect(0, 0, (st.length() * 8 + 4) * spx, 12 * spx, fill);
            if (gfx != null && gfx.ready()) gfx.text(c, st, 2 * spx, 2 * spx, spx, 0xFF58F898);
            String cost = source != null && (host.view3d || host.fx2d) ? host.r3d.costs() : "";       // 0.23: what a 3D frame takes
            if (cost.length() > 0) {
                c.drawRect(0, 12 * spx, (cost.length() * 8 + 4) * spx, 24 * spx, fill);
                if (gfx != null && gfx.ready()) gfx.text(c, cost, 2 * spx, 14 * spx, spx, 0xFF58F898);
            }
            if (source != null) postInvalidateDelayed(500);
        }
    }

    /** Short message (e.g. "DEPTH 16") centred near the top of the picture. */
    void showOsd(String text) { osd = text; osdUntil = System.currentTimeMillis() + 1500; postInvalidate(); }
    private void drawOsd(Canvas c) {
        if (System.currentTimeMillis() >= osdUntil || gfx == null || !gfx.ready()) return;
        float spx = Math.max(1, Math.round(getHeight() / 180f));
        String t = osd;
        float tw = (t.length() * 8 + 8) * spx, x = (getWidth() - tw) / 2f, y = dst.top + 12 * spx;
        fill.setColor(0xC0000000);
        c.drawRect(x, y, x + tw, y + 12 * spx, fill);
        gfx.text(c, t, x + 4 * spx, y + 2 * spx, spx, 0xFFF8E038);
    }

    private void drawBezels(Canvas c, float px) {
        c.drawColor(0xFF000000);
        float W = getWidth(), H = getHeight();
        boolean space = dst.left > 2 * px || dst.top > 2 * px;
        if (!bezels || !space) return;
        BezelTheme th = source != null ? source.theme : theme;
        if (th != null && th.block != null) {
            if (shaderFor != th) {
                shader = new BitmapShader(th.block, Shader.TileMode.REPEAT, Shader.TileMode.REPEAT);
                shaderFor = th;
            }
            m.reset();
            m.setScale(px, px);
            m.postTranslate(dst.left % (16 * px), dst.top % (16 * px));
            shader.setLocalMatrix(m);
            fill.setShader(shader);
            fill.setFilterBitmap(false);
            c.drawRect(0, 0, W, H, fill);
            fill.setShader(null);
            fill.setColor(0x9C000000);
            c.drawRect(0, 0, W, H, fill);
        }
        int accent = th != null ? th.accent : 0xFFE8C860;
        int shade = th != null ? th.shade : 0xFF283868;
        // Frame: shade, accent, black (in GBA pixels) around the picture
        fill.setColor(shade);
        c.drawRect(dst.left - 4 * px, dst.top - 4 * px, dst.right + 4 * px, dst.bottom + 4 * px, fill);
        fill.setColor(accent);
        c.drawRect(dst.left - 3 * px, dst.top - 3 * px, dst.right + 3 * px, dst.bottom + 3 * px, fill);
        fill.setColor(0xFF000000);
        c.drawRect(dst.left - 1 * px, dst.top - 1 * px, dst.right + 1 * px, dst.bottom + 1 * px, fill);
        if (hud && gfx != null && gfx.ready() && dst.left > 50 * px) drawHud(c, px, accent);
    }

    /** Compact status in the side borders, used when there is no Link screen. */
    private void drawHud(Canvas c, float px, int accent) {
        if (source != null || hudTick++ % 10 == 0) readHud();          // the overlay is drawn a few times a second, not every frame
        if (!hudInGame) return;
        float cx = dst.left / 2f, y = dst.top + 20 * px;
        center(c, hudArea, cx, y, px, accent);
        center(c, hudTime, cx, y + 12 * px, px, 0xFFF8F8F8);
        float rx = dst.right + (getWidth() - dst.right) / 2f;
        center(c, hudEnergy, rx, y, px, 0xFF10F880);
        center(c, hudMissiles, rx, y + 12 * px, px, 0xFFF8F838);
        center(c, hudBombs, rx, y + 24 * px, px, 0xFFF800F8);
    }
    private void center(Canvas c, String s, float cx, float y, float px, int color) {
        gfx.text(c, s, cx - gfx.width(s) * px / 2f, y, px, color);
    }

    private static final String[] AREAS = { "MAIN DECK", "SECTOR 1", "SECTOR 2", "SECTOR 3", "SECTOR 4", "SECTOR 5", "SECTOR 6" };
    private void readHud() {
        hudInGame = Gba.inGame();
        if (!hudInGame) return;
        int a = Native.peek(Gba.AREA);
        hudArea = a < AREAS.length ? AREAS[a] : "";
        hudEnergy = "EN " + Gba.u16(Gba.EQUIP);
        // The game holds 10 of each from the start and only counts them once the ability is downloaded (hud.c)
        int weapons = Native.peek(Gba.EQUIP + 11);
        hudMissiles = (weapons & 0x0F) != 0 ? "M " + Gba.u16(Gba.EQUIP + 4) : "";
        hudBombs = (weapons & 0x20) != 0 ? "PB " + Native.peek(Gba.EQUIP + 8) : "";
        int m = Native.peek(Gba.IGT + 1), s = Native.peek(Gba.IGT + 2);
        hudTime = Native.peek(Gba.IGT) + ":" + (m < 10 ? "0" : "") + m + ":" + (s < 10 ? "0" : "") + s;
    }
}

