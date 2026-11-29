JO_SDK_DIR ?= ../../cd_environment/sdk/joengine-2026.7
JO_ENGINE_SRC_DIR ?= $(JO_SDK_DIR)/jo_engine
COMPILER_DIR ?= $(JO_SDK_DIR)/Compiler
JO_GAME_TITLE = TWC98 NATIVE CD READER R03
JO_GAME_VERSION = V0.031
JO_GAME_RELEASE_DATE = 20261129
JO_GAME_MAKER_ID = TWC98 PORT
JO_GAME_PRODUCT_NUMBER = TWC98-R03N
JO_GAME_PERIPHERALS = J
JO_DEBUG = 1
JO_MINIMAL = 1
JO_COMPILE_WITH_FS_MODULE = 1
JO_COMPILE_WITH_PRINTF_MODULE = 1
JO_COMPILE_WITH_DUAL_CPU_MODULE = 0
JO_COMPILE_WITH_RAM_CARD_MODULE = 0
JO_GLOBAL_MEMORY_SIZE_FOR_MALLOC = 393216
JO_SCREEN_WIDTH = 352
JO_SCREEN_HEIGHT = 224
JO_FRAMERATE = 1
JO_CD_SECTOR_SIZE = 2352
SRCS = main.c twc_import.c twc_cd_smoke.c backend/twc_cd_reader.c backend/twc_cd_hw.c
_CCFLAGS += -I$(CURDIR)/backend

include $(COMPILER_DIR)/COMMON/jo_engine_makefile

OBJS += twc_import_shims.o
game.elf: twc_import_shims.o
game.iso: cd/PALIMP.BIN cd/TEXIMP.BIN cd/TECMO.DAT cd/TITLE_W.BIN

twc_import_shims.o: twc_import_shims.s
	$(CC) -m2 -mb -c $< -o $@

main.o twc_import.o: twc_import.h import_blob_constants.h
main.o: twc_runtime.h
main.o twc_cd_smoke.o: twc_cd_smoke.h
twc_cd_smoke.o backend/twc_cd_reader.o backend/twc_cd_hw.o: backend/twc_cd.h
backend/twc_cd_reader.o backend/twc_cd_hw.o: backend/twc_cd_internal.h
