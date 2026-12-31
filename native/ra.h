/* Fusion Dual: RetroAchievements, softcore only (ra.c), from 0.12 (Dual Playbook 13).
 * rajni.c gives it to Java (Native.ra*); tests/ra runs it on the PC against mock servers. Fire Emblem Dual 0.43's ra.h
 * (Shantae Dual 0.61's for the Game Boy Advance), with RA's stand-in set for an untested ROM (event 102). */
#ifndef FUS_RA_H
#define FUS_RA_H

#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

/* Our own events, past rc_client's (RC_CLIENT_EVENT_*, 1-19). */
#define FUS_RA_EV_LOGIN 100   /* id: 0 or rc_client's error; title: the user's name or the error */
#define FUS_RA_EV_LOAD  101   /* id: 0 or the error; points: game id; title: the game or the error;
                                 description: "unlocked/total"; badge: the game's icon name */
/* The ROM's hash is on RA but not linked to the set: RA answers with a stand-in game whose ID is past a billion (RAWeb's
 * VirtualGameIdService: 1,000,000,000 + the game's ID for a ROM known not to work, 1,100,000,000 + for one not tested,
 * 1,200,000,000 + for one that needs a patch) and one entry of its own, "Unsupported Game Version". id: the kind (0 not
 * working, 1 not tested, 2 needs a patch, 3 another); points: the real game's ID; title: the stand-in's title;
 * description: the ROM's hash. The host unloads it (no list, no cards, no counts). */
#define FUS_RA_EV_UNSUPPORTED 102
#define FUS_RA_VIRTUAL_ID 1000000000u

typedef struct {
    unsigned id;
    const char *url;          /* valid until fus_ra_reply(id, ...) */
    const char *post;         /* NULL for a GET */
    const char *content_type; /* NULL: application/x-www-form-urlencoded */
} fus_ra_request_t;

int fus_ra_init(void);                       /* the client, softcore. 1 = ready */
void fus_ra_set_host(const char *host);      /* NULL or "": RetroAchievements.org (the tests' mock only) */
void fus_ra_login(const char *user, const char *secret, int is_token);
void fus_ra_logout(void);
void fus_ra_load_game(const char *rom_path); /* hashes the ROM (rcheevos' own GBA hash: the file's MD5), then its set */
void fus_ra_unload_game(void);
void fus_ra_live(int live);                  /* 1: a game is loaded (gba_load); 0 before gba_unload */
void fus_ra_reset(void);                     /* the game reset, or a new game without a state: counts start again */
void fus_ra_idle(void);                      /* while paused: pings and retries */

/* Once after every gba_run() of the app's frame loop (gbajni.c runFrame), on the emulation thread: fast-forward and
 * rewind frames too; none while paused. */
void fus_ra_frame(void);

/* Progress beside a save state, "<state>.ra" (.tmp, then renamed). saved: after the state's file is written (none
 * kept when no set is loaded and nothing waits: an old file goes). loaded: after a state loads (no file: every count
 * starts again). Before the set has come, a loaded state's bytes wait and go in when it loads. */
void fus_ra_state_saved(const char *state_path);
void fus_ra_state_loaded(const char *state_path);

/* The network: the host takes each request, does it, and answers it. */
int fus_ra_next_request(fus_ra_request_t *out, int wait_ms);   /* 1 = a request in out */
void fus_ra_reply(unsigned id, int http_status, const char *body, size_t len);
int fus_ra_pending(void);                    /* requests not yet answered */

/* Events for the host's messages: "type\x1fid\x1fpoints\x1ftitle\x1fdescription\x1fframe\x1fbadge". 0 = none
 * waiting. badge: the achievement's badge name on RA; for the set's load the game's icon name; for a bonus set
 * complete that set's icon name; else "". RA's own warning entries give no event. */
int fus_ra_poll_event(char *out, size_t size);

size_t fus_ra_user(char *out, size_t size);   /* "user\x1ftoken\x1fsoftcore score" or "" */
size_t fus_ra_game(char *out, size_t size);   /* "game id\x1ftitle\x1funlocked\x1ftotal\x1fhash" or "" (none for a stand-in) */
/* The ACHIEVEMENTS page: the set's whole list, grouped as rc_client groups it for a player (active challenges,
 * recently unlocked, almost there, not yet sent, locked, unsupported, unlocked). malloc'd, the caller frees; NULL when
 * no set is loaded (or only RA's stand-in for an unsupported ROM). Records split by \x1e, fields by \x1f (control
 * characters in RA's text become spaces):
 *   the set:  "title\x1funlocked\x1ftotal\x1fpoints unlocked\x1fpoints in all\x1funsupported\x1ficon"
 *   then one per achievement, in the list's order:
 *             "bucket\x1fid\x1fpoints\x1ftitle\x1fdescription\x1fprogress\x1fpercent\x1funlock time\x1ftype\x1frarity\x1fbadge"
 *   bucket: RC_CLIENT_ACHIEVEMENT_BUCKET_*; progress: "12/600" for a counted one, else ""; percent: 0-100;
 *   unlock time: Unix seconds, 0 = locked; type: RC_CLIENT_ACHIEVEMENT_TYPE_* (1 missable, 2 progression, 3 win);
 *   rarity: the share of RA's players who have it (softcore), 0 if the server didn't say; icon, badge: the picture
 *   names on RA. RA's warning entries are left out of the list and every count (fus_ra_game's and the load event's too). */
char *fus_ra_list(size_t *len);
size_t fus_ra_user_agent_clause(char *out, size_t size);   /* "rcheevos/12.3" */
void fus_ra_frame_clock(int on);             /* tests: rc_client's clock counts frames (60 a second) */

#ifdef __cplusplus
}
#endif
#endif
