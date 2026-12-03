# KallistiOS Makefile (run through build.sh, which sets up the KOS environment)
TARGET = baja.elf
S = ../ps1/src
OBJS = main_dc.o game.o soft.o gfx_pvr.o
KOS_CFLAGS += -I$(S) -I. -O3 -DDC_PVR -DNO_SOFT_GFX -Dsnd_track=soft_snd_track -Dsnd_options=soft_snd_options -Dsnd_engine=soft_snd_engine $(EXTRA)

all: $(TARGET)
include $(KOS_BASE)/Makefile.rules

game.o: $(S)/game.c
	kos-cc $(KOS_CFLAGS) -Usnd_track -Usnd_options -Usnd_engine -c $< -o $@
soft.o: $(S)/soft.c
	kos-cc $(KOS_CFLAGS) -c $< -o $@
gfx_pvr.o: gfx_pvr.c
	kos-cc $(KOS_CFLAGS) -c $< -o $@
main_dc.o: main_dc.c
	kos-cc $(KOS_CFLAGS) -Usnd_track -Usnd_options -Usnd_engine -c $< -o $@
$(TARGET): $(OBJS)
	kos-cc -o $(TARGET) $(OBJS) -lm
clean:
	rm -f $(TARGET) *.o
