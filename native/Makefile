# Builds mGBA (libretro, static) + glue for a target.
#   make TARGET=android   -> out/android/libfusiondual.so
#   make TARGET=host      -> out/host/drive (desktop test driver)
# MGBA = mGBA checkout (libretro/mgba @ 7a12d6d) with mgba-dual.patch applied (tools/setup_toolchain.sh does both).
TARGET ?= android
ROOT := $(abspath ..)
OBJDIR := $(ROOT)/out/$(TARGET)/obj
SRCS := $(filter-out src/platform/libretro/libretro.c,$(shell cat mgba_sources.txt))
DEFS := -DCOLOR_16_BIT -DCOLOR_5_6_5 -DDISABLE_THREADING -DENABLE_DIRECTORIES -DENABLE_VFS -DENABLE_VFS_FD \
  -DHAVE_FREELOCALE -DHAVE_FUTIMENS -DHAVE_LOCALE -DHAVE_LOCALTIME_R -DHAVE_NEWLOCALE -DHAVE_PTHREAD_CREATE \
  -DHAVE_REALPATH -DHAVE_SETLOCALE -DHAVE_STRDUP -DHAVE_STRLCPY -DHAVE_STRNDUP -DHAVE_USELOCALE -DHAVE_VASPRINTF \
  -DMGBA_STANDALONE -DMINIMAL_CORE=2 -DM_CORE_GB -DM_CORE_GBA -DM_PI=3.14159265358979323846 -DUSE_PTHREADS \
  -D_GNU_SOURCE -D__LIBRETRO__ -DNDEBUG
INCS := -I$(ROOT)/native/mgba_include -I$(MGBA)/src -I$(MGBA)/include -I$(MGBA)/src/platform/libretro
ifeq ($(TARGET),android)
CC := clang --target=aarch64-linux-android23 --sysroot=$(ROOT)/out/sysroot
TFLAGS := -O2 -fPIC -ffunction-sections -fdata-sections -fvisibility=hidden -DANDROID
CFLAGS := $(TFLAGS) -DHAVE_STRTOF_L
else
CC := clang
TFLAGS := -O2 -g -fPIC
CFLAGS := $(TFLAGS) -DGBX_TRACE
endif
CFLAGS += $(DEFS) $(INCS) -fwrapv -std=gnu11 -Wno-everything
OBJS := $(patsubst %.c,$(OBJDIR)/%.o,$(SRCS)) $(OBJDIR)/mgba_version.o
$(OBJDIR)/mgba_version.o: mgba_version.c
	@mkdir -p $(dir $@)
	@$(CC) $(CFLAGS) -c $< -o $@
$(OBJDIR)/%.o: $(MGBA)/%.c
	@mkdir -p $(dir $@)
	@$(CC) $(CFLAGS) -c $< -o $@
$(ROOT)/out/$(TARGET)/libmgba.a: $(OBJS)
	@llvm-ar rcs $@ $^
# RetroAchievements, softcore (0.12, Dual Playbook 13): rcheevos 12.3.0 (native/rcheevos, MIT; Fire Emblem Dual 0.43's
# copy, the same as Shantae Dual's and Portrait of Ruin Dual's), the parts rc_client needs. Hashing only for cartridges
# (ra.c hashes the ROM file): no disc, zip or encrypted formats. A release build (-DNDEBUG: no assert() strings),
# without mGBA's flags and headers. Its sources are named relative (make runs in native/), so no build path reaches
# the library's strings.
RC := rcheevos
RC_SRCS := $(shell cd $(RC)/src && find . -name '*.c' | sed 's|^\./||' | sort)
RC_DEFS := -DRC_DISABLE_LUA=1 -DRC_HASH_NO_DISC -DRC_HASH_NO_ENCRYPTED -DRC_HASH_NO_ZIP -DNDEBUG
RCFLAGS := $(TFLAGS) -fwrapv -std=gnu99 -Wno-everything $(RC_DEFS) -I$(RC)/include -I$(RC)/src
RC_OBJS := $(addprefix $(OBJDIR)/rc/,$(subst /,_,$(RC_SRCS:.c=.o)))
define rc_rule
$(OBJDIR)/rc/$(subst /,_,$(1:.c=.o)): $(RC)/src/$(1)
	@mkdir -p $$(dir $$@)
	@$$(CC) $$(RCFLAGS) -c -o $$@ $$<
endef
$(foreach s,$(RC_SRCS),$(eval $(call rc_rule,$(s))))
RA_OBJS := $(OBJDIR)/ra.o $(OBJDIR)/rajni.o
$(OBJDIR)/ra.o: ra.c ra.h gbacore.h
	@mkdir -p $(OBJDIR)
	$(CC) $(RCFLAGS) -c ra.c -o $@
$(OBJDIR)/rajni.o: rajni.c ra.h
	@mkdir -p $(OBJDIR)
	$(CC) $(RCFLAGS) -c rajni.c -o $@
GLUE := gbacore.c extract.c titlemusic.c rewind.c fusionwide.c
android host: titlemusic.h savefile.h fusionwide.h
android: $(ROOT)/out/android/libmgba.a $(RA_OBJS) $(RC_OBJS) gbajni.c $(GLUE) ra.h jni.map
	$(CC) $(CFLAGS) -shared -nostdlib -fuse-ld=lld -Wl,--gc-sections -Wl,-soname,libfusiondual.so \
	  -Wl,--version-script=jni.map -Wl,-z,max-page-size=16384 -Wl,-s \
	  gbajni.c $(GLUE) $(RA_OBJS) $(RC_OBJS) $(ROOT)/out/android/libmgba.a -L$(ROOT)/out/sysroot/usr/lib -lbuiltins -lm -llog -ldl -lc \
	  -o $(ROOT)/out/android/libfusiondual.so
host: $(ROOT)/out/host/libmgba.a drive.c $(GLUE)
	$(CC) $(CFLAGS) drive.c $(GLUE) $(ROOT)/out/host/libmgba.a -lm -o $(ROOT)/out/host/drive
