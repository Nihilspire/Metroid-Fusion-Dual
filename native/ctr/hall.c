/* hall.c - the mission reports signed on the Link screen (fuslink.c), kept for SIGNED CARDS in the menus (fusmenu.c). link.js keeps them in the page's own store
 * (fd.hall); here each is a line in hall.txt and its signature a picture beside it, sig-<time>.pgm, both in the data folder and readable on a PC. The newest 20 stay,
 * as on Android. Lines from before 0.7 have no tank counts: a card shows what it has. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "dual3ds.h"

#define MOST 20
static Card cards[MOST + 1]; static int n, loaded;
static Img *ink; static uint32_t inkOf;

static void sigPath(char *p, size_t len, uint32_t t) { snprintf(p, len, "%s/sig-%lu.pgm", app_data_dir(), (unsigned long)t); }
static void load(void) {
    if (loaded) return;
    loaded = 1; n = 0;
    char p[400], line[200]; snprintf(p, sizeof p, "%s/hall.txt", app_data_dir());
    sd_wait(); sd_recover(p);
    FILE *f = fopen(p, "r"); if (!f) return;
    while (fgets(line, sizeof line, f)) {
        Card c; memset(&c, 0, sizeof c); c.et = c.mt = c.pt = c.ab = -1;
        char *t = strtok(line, " \r\n"); int k = 0;
        for (; t; t = strtok(NULL, " \r\n"), k++) {
            if (k == 0) { snprintf(c.date, sizeof c.date, "%s", t); continue; }
            if (k == 1) { snprintf(c.clock, sizeof c.clock, "%s", t); continue; }
            if (!strcmp(t, "dev")) { c.dev = 1; continue; }
            if (!strncmp(t, "sig-", 4)) { c.t = (uint32_t)strtoul(t + 4, NULL, 10); continue; }
            char *v = strtok(NULL, " \r\n"); if (!v) break;
            if (!strcmp(t, "time")) snprintf(c.time, sizeof c.time, "%s", v);
            else if (!strcmp(t, "items")) c.percent = atoi(v);
            else if (!strcmp(t, "et")) c.et = atoi(v);
            else if (!strcmp(t, "mt")) c.mt = atoi(v);
            else if (!strcmp(t, "pt")) c.pt = atoi(v);
            else if (!strcmp(t, "ab")) c.ab = atoi(v);
        }
        if (k < 3 || !c.t) continue;
        if (n == MOST) { memmove(cards, cards + 1, sizeof cards[0] * (MOST - 1)); n--; }        /* its picture stays on the card: 0.6 and older kept them all */
        cards[n++] = c;
    }
    fclose(f);
}
static int store(void) {
    char p[400], *b = malloc((size_t)n * 120 + 1); if (!b) return 0;
    size_t k = 0; b[0] = 0;
    for (int i = 0; i < n; i++) {
        const Card *c = &cards[i];
        k += (size_t)snprintf(b + k, 120, "%s %s time %s items %d%%%s sig-%lu.pgm", c->date, c->clock, c->time, c->percent, c->dev ? " dev" : "", (unsigned long)c->t);
        if (c->et >= 0) k += (size_t)snprintf(b + k, 50, " et %d mt %d pt %d ab %d", c->et, c->mt, c->pt, c->ab);
        b[k++] = '\n';
    }
    snprintf(p, sizeof p, "%s/hall.txt", app_data_dir());
    sd_write_later(p, b, k);
    return 1;
}
int hall_count(void) { load(); return n; }
const Card *hall_card(int i) { load(); return i >= 0 && i < n ? &cards[i] : NULL; }
int hall_add(const Card *c, const uint8_t *sig, int w, int h) {
    load();
    size_t len = (size_t)w * h; char *b = malloc(len + 32), p[400]; if (!b) return 0;
    size_t k = (size_t)snprintf(b, 32, "P5\n%d %d\n255\n", w, h);
    for (size_t i = 0; i < len; i++) b[k + i] = sig[i] ? (char)255 : 0;
    sigPath(p, sizeof p, c->t); sd_write_later(p, b, k + len);
    cards[n++] = *c;
    if (n > MOST) { sigPath(p, sizeof p, cards[0].t); sd_wait(); remove(p); memmove(cards, cards + 1, sizeof cards[0] * MOST); n--; }
    return store();
}
int hall_delete(int i) {
    load();
    if (i < 0 || i >= n) return 0;
    char p[400]; sigPath(p, sizeof p, cards[i].t);
    memmove(cards + i, cards + i + 1, sizeof cards[0] * (size_t)(n - i - 1)); n--;
    if (!store()) return 0;
    sd_wait(); remove(p);                                   /* the list first: a card is never listed without its picture */
    return 1;
}
/* the signature's ink, one kept at a time: its alpha is the ink, its colour white */
const Img *hall_ink(int i) {
    const Card *c = hall_card(i); if (!c) return NULL;
    if (inkOf == c->t) return ink;
    img_free(ink); ink = NULL; inkOf = c->t;
    char p[400]; sigPath(p, sizeof p, c->t); sd_wait();
    FILE *f = fopen(p, "rb"); if (!f) return NULL;
    int w = 0, h = 0;
    if (fscanf(f, "P5 %d %d 255", &w, &h) == 2 && fgetc(f) != EOF && w > 0 && h > 0 && w <= LINK_W && h <= LINK_H) {
        ink = img_new(w, h, 1);
        if (fread(ink->a, 1, (size_t)w * h, f) != (size_t)w * h) { img_free(ink); ink = NULL; }
        else for (int k = 0; k < w * h; k++) ink->px[k] = 0xFFFF;
    }
    fclose(f);
    return ink;
}
