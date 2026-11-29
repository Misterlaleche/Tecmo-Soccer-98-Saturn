JO_SDK_DIR ?= ../cd_environment/sdk/joengine-2026.7
JO_ENGINE_SRC_DIR ?= $(JO_SDK_DIR)/jo_engine
COMPILER_DIR ?= $(JO_SDK_DIR)/Compiler

JO_GAME_TITLE = TWC98 NATIVE DIAGNOSTIC R01
JO_GAME_VERSION = V0.010
JO_GAME_RELEASE_DATE = 20261129
JO_GAME_MAKER_ID = TWC98 PORT
JO_GAME_PRODUCT_NUMBER = TWC98-R01
JO_GAME_PERIPHERALS = J
JO_MINIMAL = 1
JO_COMPILE_WITH_FS_MODULE = 1
JO_COMPILE_WITH_PRINTF_MODULE = 1
JO_COMPILE_WITH_DUAL_CPU_MODULE = 0
JO_COMPILE_WITH_RAM_CARD_MODULE = 0
JO_CD_SECTOR_SIZE = 2352
JO_GLOBAL_MEMORY_SIZE_FOR_MALLOC = 65536

SRCS = main.c components/twc_probe.c components/twc_probe_checks.c
include $(COMPILER_DIR)/COMMON/jo_engine_makefile

# The common makefile expands prerequisites at include time. The explicit
# dependency below also covers our assembler object, appended afterwards.
OBJS += components/twc_probe_call.o
game.elf: components/twc_probe_call.o
game.iso: cd/MATINIT.BIN cd/FLAGSET.BIN

components/twc_probe_call.o: components/twc_probe_call.s
	$(CC) -m2 -mb -c $< -o $@

main.o components/twc_probe.o components/twc_probe_checks.o: components/twc_probe.h
components/twc_probe.o components/twc_probe_checks.o: components/twc_probe_internal.h
