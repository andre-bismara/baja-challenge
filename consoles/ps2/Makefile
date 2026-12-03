# ps2sdk Makefile (run through build.sh)
EE_BIN = build/BAJA.ELF
S = ../ps1/src
EE_OBJS = build/main_ps2.o build/game.o build/soft.o build/audsrv_irx.o
EE_CFLAGS += -O3 -DPS2_GS -DNO_SOFT_GFX -I$(S) -I$(GSKIT)/include
EE_LDFLAGS += -L$(GSKIT)/lib
EE_LIBS = -lgskit -ldmakit -laudsrv -lcdvd -lpad -lpatches
all: $(EE_BIN)
build/main_ps2.o: main_ps2.c
	$(EE_CC) $(EE_CFLAGS) $(EE_INCS) -c $< -o $@
build/game.o: $(S)/game.c
	$(EE_CC) $(EE_CFLAGS) $(EE_INCS) -c $< -o $@
build/soft.o: $(S)/soft.c
	$(EE_CC) $(EE_CFLAGS) $(EE_INCS) -Dsnd_track=soft_snd_track -Dsnd_options=soft_snd_options -Dsnd_engine=soft_snd_engine -c $< -o $@
build/audsrv_irx.c: $(PS2SDK)/iop/irx/audsrv.irx
	bin2c $< $@ audsrv_irx
build/audsrv_irx.o: build/audsrv_irx.c
	$(EE_CC) $(EE_CFLAGS) $(EE_INCS) -c $< -o $@
include $(PS2SDK)/samples/Makefile.pref
include $(PS2SDK)/samples/Makefile.eeglobal
