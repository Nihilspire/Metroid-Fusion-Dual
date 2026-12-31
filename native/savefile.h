#pragma once
#include <stdio.h>
#include <unistd.h>

// Only the emulation thread writes these files. Keep the previous file until
// the complete replacement has reached disk and the stream closed cleanly.
static int save_replace(const char *path, const void *data, size_t size) {
  char tmp[1024];
  int len = snprintf(tmp, sizeof tmp, "%s.tmp", path);
  if (len < 0 || (size_t)len >= sizeof tmp || !data || !size) return 0;
  FILE *f = fopen(tmp, "wb");
  if (!f) return 0;
  int ok = fwrite(data, 1, size, f) == size && !ferror(f)
           && fflush(f) == 0 && fsync(fileno(f)) == 0;
  if (fclose(f) != 0) ok = 0;
  if (ok && rename(tmp, path) == 0) return 1;
  remove(tmp);
  return 0;
}
