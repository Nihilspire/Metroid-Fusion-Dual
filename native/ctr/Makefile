# Fusion Dual 3DS (alpha): mGBA (libretro fork @ 7a12d6d + ../mgba-dual.patch) + gbacore3ds.c + the 3DS frontend -> .3dsx. From Fire Emblem Dual 3DS's Makefile.
#   make -C native/ctr MGBA=$HOME/src/mgba-fusion OUT=$HOME/fusion-work/ctr/build
# Needs devkitPro's 3ds-dev. The 3D scene is made from Scene3D.java (and Gba.java's constants) by tools/java2cpp.py at build time, so it has one source.
DEVKITPRO	?= /opt/devkitpro
DEVKITARM	?= $(DEVKITPRO)/devkitARM
MGBA		?= $(HOME)/src/mgba-fusion
OUT		?= $(HOME)/fusion-work/ctr/build
OBJDIR		?= $(OUT)/obj
VERSION		:= 0.7-alpha
JAVA		:= ../../app/src/com/jack/fusiondual

PREFIX		:= $(DEVKITARM)/bin/arm-none-eabi-
CC		:= $(PREFIX)gcc
CXX		:= $(PREFIX)g++
ARCH		:= -march=armv6k -mtune=mpcore -mfloat-abi=hard -mtp=soft

MDEFS		:= -D__3DS__ -DCOLOR_16_BIT -DCOLOR_5_6_5 -DENABLE_DIRECTORIES -DENABLE_VFS -DENABLE_VFS_FD -DHAVE_LOCALE -DHAVE_NEWLOCALE -DHAVE_FREELOCALE -DHAVE_USELOCALE -DHAVE_STRTOF_L -DHAVE_STRDUP -DHAVE_STRLCPY -DHAVE_STRNDUP -DHAVE_VASPRINTF \
		   -DMGBA_STANDALONE -DM_CORE_GB -DM_CORE_GBA -DM_PI=3.14159265358979323846 -D_GNU_SOURCE -D__LIBRETRO__ -DNDEBUG -DSMA_CTR -DLOG_SILENT
MINCS		:= -I$(DEVKITPRO)/libctru/include -I../mgba_include -I$(MGBA)/src -I$(MGBA)/include -I$(MGBA)/src/platform/libretro -I.
MFLAGS		:= -O3 -fomit-frame-pointer -ffast-math -fwrapv -std=gnu11 -ffunction-sections -fdata-sections -w $(ARCH) $(MDEFS) $(MINCS)
CFLAGS		:= -O2 -ffunction-sections -fdata-sections $(ARCH) -D__3DS__ -DVERSION_3DS=\"$(VERSION)\" -I$(DEVKITPRO)/libctru/include -I. -Wall -Wextra -Wno-unused-parameter -Wno-missing-field-initializers -Wno-format-truncation -Wno-misleading-indentation -std=gnu11 $(EXTRA)
CXXFLAGS	:= -O2 -fwrapv -ffunction-sections -fdata-sections -fno-exceptions -fno-rtti -fno-unwind-tables -fno-asynchronous-unwind-tables $(ARCH) -D__3DS__ -DVERSION_3DS=\"$(VERSION)\" -I$(DEVKITPRO)/libctru/include -I. -I$(OBJDIR) -Wno-narrowing -w -std=gnu++17 $(EXTRA)
LDFLAGS		:= -specs=3dsx.specs $(ARCH) -Wl,--gc-sections -L$(DEVKITPRO)/libctru/lib

SKIP		:= src/platform/libretro/libretro.c src/platform/posix/memory.c src/gba/renderers/gl.c
SRCS		:= $(filter-out $(SKIP),$(shell cat ../mgba_sources.txt)) src/util/memory.c src/feature/thread-proxy.c src/feature/video-logger.c src/gba/extra/proxy.c src/gb/extra/proxy.c src/core/input.c
OBJS		:= $(patsubst %.c,$(OBJDIR)/core/%.o,$(SRCS)) $(OBJDIR)/mgba_version.o $(OBJDIR)/gbacore3ds.o \
		   $(OBJDIR)/main.o $(OBJDIR)/top3d.o $(OBJDIR)/quad_shbin.o $(OBJDIR)/scene_shbin.o $(OBJDIR)/canvas.o $(OBJDIR)/fusgfx.o $(OBJDIR)/fuslink.o $(OBJDIR)/fusmenu.o $(OBJDIR)/fusscene.o $(OBJDIR)/hall.o $(OBJDIR)/sdwrite.o $(OBJDIR)/rewind.o

all: $(OUT)/Fusion\ Dual\ 3DS.3dsx

$(OBJDIR)/core/%.o: $(MGBA)/%.c
	@mkdir -p $(dir $@)
	@$(CC) $(MFLAGS) -c $< -o $@
$(OBJDIR)/mgba_version.o: ../mgba_version.c
	@mkdir -p $(dir $@)
	@$(CC) $(MFLAGS) -c $< -o $@
$(OBJDIR)/gbacore3ds.o: gbacore3ds.c gbacore.h
	@mkdir -p $(dir $@)
	$(CC) $(MFLAGS) -c $< -o $@
$(OBJDIR)/rewind.o: ../rewind.c gbacore.h
	@mkdir -p $(dir $@)
	$(CC) $(MFLAGS) -c $< -o $@
$(OBJDIR)/%_shbin.o: %.v.pica
	@mkdir -p $(dir $@)
	$(DEVKITPRO)/tools/bin/picasso -o $(OBJDIR)/$*.shbin $<
	cd $(OBJDIR) && $(DEVKITPRO)/tools/bin/bin2s $*.shbin > $*_shbin.s
	$(CC) $(ARCH) -x assembler -c $(OBJDIR)/$*_shbin.s -o $@
$(OBJDIR)/scene3d_gen.h: $(JAVA)/Scene3D.java $(JAVA)/Gba.java ../../tools/java2cpp.py
	@mkdir -p $(dir $@)
	python3 ../../tools/java2cpp.py $(JAVA)/Scene3D.java $@ $(JAVA)/Gba.java
$(OBJDIR)/top3d.o: top3d.cpp top3d.h dual3ds.h jrt.h $(OBJDIR)/scene3d_gen.h
	$(CXX) $(CXXFLAGS) -c $< -o $@
$(OBJDIR)/%.o: %.c dual3ds.h top3d.h pace.h gbacore.h Makefile
	@mkdir -p $(dir $@)
	$(CC) $(CFLAGS) -c $< -o $@

$(OUT)/fusiondual3ds.elf: $(OBJS)
	$(CC) $(LDFLAGS) $(OBJS) -lcitro3d -lctru -lm -o $@

$(OUT)/icon.png: ../../app/res/mipmap-xxxhdpi/ic_launcher.png
	convert "$<" -filter box -resize 48x48 $@

# remade when the Makefile changes too (VERSION is here): it used to keep the first build's version (0.3-alpha said 0.1-alpha)
$(OUT)/fusiondual3ds.smdh: $(OUT)/icon.png Makefile
	$(DEVKITPRO)/tools/bin/smdhtool --create "Fusion Dual" "$(VERSION): the game in 3D + a Link screen" "Fan port" $< $@

$(OUT)/Fusion\ Dual\ 3DS.3dsx: $(OUT)/fusiondual3ds.elf $(OUT)/fusiondual3ds.smdh
	$(DEVKITPRO)/tools/bin/3dsxtool $< "$@" --smdh=$(OUT)/fusiondual3ds.smdh
	@ls -la "$@"

clean:
	rm -rf $(OBJDIR) $(OUT)/*.elf $(OUT)/*.3dsx $(OUT)/*.smdh $(OUT)/icon.png

.PHONY: all clean
