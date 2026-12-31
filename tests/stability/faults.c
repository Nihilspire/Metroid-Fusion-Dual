// Compile in a temporary directory with -I native. Simulate storage and allocation failures.
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>
#include <string.h>

static int failure;
static int close_test(FILE *f) { int rc = fclose(f); return failure == 3 ? EOF : rc; }
#define fwrite(p,s,n,f) fwrite(p,s,(failure == 1 ? (n)-1 : (n)),f)
#define fsync(fd) (failure == 2 ? -1 : fsync(fd))
#define fclose close_test
#define rename(a,b) (failure == 4 ? -1 : rename(a,b))
#include "savefile.h"
#undef fwrite
#undef fsync
#undef fclose
#undef rename

static int fail_at;
static void *allocate(size_t n) { return --fail_at == 0 ? NULL : malloc(n); }
#define malloc allocate
#include "rewind.c"
#undef malloc

static unsigned frame;
size_t gba_raw_state_size(void) { return sizeof frame; }
int gba_raw_state_save(void *buf) { memcpy(buf,&frame,sizeof frame); return 1; }
int gba_raw_state_load(const void *buf) { memcpy(&frame,buf,sizeof frame); return 1; }

int main(void) {
  assert(save_replace("slot.st","old",3));
  for (failure=1; failure<=4; failure++) {
    assert(!save_replace("slot.st","new",3));
    assert(access("slot.st.tmp",F_OK) != 0);
    FILE *f=fopen("slot.st","rb"); char bytes[3];
    assert(f && fread(bytes,1,3,f)==3 && !memcmp(bytes,"old",3)); fclose(f);
  }
  failure=0;
  assert(save_replace("slot.st","new",3));
  rw_set(1,4,1);
  for (frame=1; frame<=1025; frame++) rw_take();
  assert(rwCap==rwN && rwN==1024);
  fail_at=1; frame=1234; rw_take(); // failed delta
  fail_at=2; frame=4321; rw_take(); // failed ring growth
  frame=6789; rw_take();
  for (int i=1025; i>0; i--) assert(rw_step()==1 && frame==(unsigned)i);
  assert(!rw_step() && frame==1);
  rw_set(0,4,1);
  puts("PASS: short write, sync, close, rename, delta and ring failures");
}
