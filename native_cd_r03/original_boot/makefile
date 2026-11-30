JO_SDK_DIR ?= ../../cd_environment/sdk/joengine-2026.7
JO_ENGINE_SRC_DIR ?= $(JO_SDK_DIR)/jo_engine
COMPILER_DIR ?= $(JO_SDK_DIR)/Compiler
JO_GAME_TITLE = TECMO WORLD CUP 98 V9
JO_GAME_VERSION = V0.090
JO_GAME_RELEASE_DATE = 20261130
JO_GAME_MAKER_ID = TWC98 PORT
JO_GAME_PRODUCT_NUMBER = TWC98-O03
JO_GAME_PERIPHERALS = J
JO_MINIMAL = 1
JO_DEBUG = 1
JO_COMPILE_WITH_FS_MODULE = 1
JO_COMPILE_WITH_PRINTF_MODULE = 1
JO_COMPILE_WITH_DUAL_CPU_MODULE = 0
JO_COMPILE_WITH_RAM_CARD_MODULE = 0
JO_COMPILE_WITH_LOW_WORK_RAM_CODE = 0
JO_CD_SECTOR_SIZE = 2352
JO_GLOBAL_MEMORY_SIZE_FOR_MALLOC = 32768

# Native SGL starts in mode0x1c (704 interlaced, system clock1). Match that
# clock during Jo initialization so native SGL need not reset the VDPs again.
# Set TWC_BOOT_NATIVE_CLOCK=0 only for the controlled 320/352 comparison.
TWC_CONSOLE_MODE ?= 0
TWC_BOOT_NATIVE_CLOCK ?= 1
ifeq ($(TWC_CONSOLE_MODE),1)
JO_SCREEN_HEIGHT = 224
ifeq ($(TWC_BOOT_NATIVE_CLOCK),1)
JO_SCREEN_WIDTH = 352
else
JO_SCREEN_WIDTH = 320
endif
endif

SRCS = main.c
include $(COMPILER_DIR)/COMMON/jo_engine_makefile

main.o: payload_generated.h boot_status.h boot_load.h arcade_draw.h
game.iso: cd/PROGRAM.BIN cd/KERNEL.BIN cd/TRANSFER.BIN $(wildcard cd/*.DAT cd/*.BIN cd/*.SEQ)
