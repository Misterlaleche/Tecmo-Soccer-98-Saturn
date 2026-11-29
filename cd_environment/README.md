# CD diagnostic environment

This directory prepares a Jo Engine SDK, builds an existing diagnostic project,
and captures real Mednafen execution. The SDK's unmodified minimal sample is used
only to validate the environment. It is not a Tecmo World Cup '98 port.

## Recreate the environment

Run these commands from this directory, substituting the actual supplied files:

```bash
python setup_sdk.py --archive /path/to/joengine.zip --appimage /path/to/mednafen.AppImage
python -m pip install --target ./python_deps pycdlib==1.22.0
```

`setup_sdk.py` checks the audited SDK SHA-256, extracts selected files without
changing their contents, and preserves executable modes. It includes Linux GCC
8.2.0/binutils 2.31, target libraries, the target headers under
`Compiler/WINDOWS/sh-elf/include`, common build/boot utilities, engine source,
documentation, and two original SDK samples. The Linux makefile intentionally
uses those target headers. They are not Windows host headers.

No global OS or display changes are needed. This environment has Python 3,
GNU make, `readelf`, and FFmpeg. Ordinary `apt-get download genisoimage` failed
because package metadata was unavailable. PyCdlib 1.22.0 was installed successfully
into this directory with pip.

## Build the real diagnostic project

The project owns its `main.c`, component source, assets, and `makefile`:

```bash
python build_project.py /path/to/native_probe
```

The wrapper passes the prepared SDK paths and the local ISO builder to make. A
lock serializes builds because Jo Engine shares engine object files between
projects. Set `JO_SDK_DIR` to override the default SDK location.

For a small diagnostic with CD reads and text, these make options were compiled
successfully with no warnings:

```make
JO_MINIMAL = 1
JO_DEBUG = 1
JO_COMPILE_WITH_FS_MODULE = 1
JO_COMPILE_WITH_PRINTF_MODULE = 1
JO_COMPILE_WITH_DUAL_CPU_MODULE = 0
```

The common makefile supplies `-m2`, `-std=gnu99`, `-fms-extensions`, the engine and
target-header include directories, and LTO. C symbols have a leading underscore
in this SH ABI. Assembly component files need an explicit SH compiler rule;
do not allow make's host `.s.o` rule to choose a host assembler.

The default linker starts at `0x06004000`. Its default malloc pool makes the
minimal FS/text sample's `.bss` extend through `0x0607037c`. Therefore original
game addresses `0x0605a670` and `0x0605ac54` are occupied by the SDK: use properly
relocated/reserved storage for copied helpers, not writes to those fixed addresses.

## ISO/BIN/CUE creation

`bin/mkisofs` is a strict adapter for the exact Jo Engine command line. PyCdlib
masters the ISO9660 filesystem; the generated Saturn IP data is placed into the
reserved 32 KiB system area. The adapter adds 150 trailing padding sectors and
records file extents and hashes in `game.iso.meta.json`. The SDK's own
`JoEngineCueMaker` and `JoEngineIsoToBin` then create `MODE1/2352` BIN/CUE output.

Only the documented options used by this build are supported. Other options,
including `-sort`, fail explicitly. Asset names are mapped to uppercase ISO9660
names; case collisions and symlinks fail explicitly. The required `0.BIN` is
added first. This is not a general-purpose replacement for mkisofs.

## Capture actual diagnostic execution

Use a new output directory for every boot so no old autosave is loaded:

```bash
python run_headless.py /path/to/native_probe/game.cue \
  --bios /path/to/mpr-17933.bin \
  --out-dir /path/to/evidence/run01 \
  --seconds 15
```

The runner uses Mednafen 1.32.1, `SDL_VIDEODRIVER=dummy`, and
`-video.driver softfb`. It sets USA region with the supplied USA/EU BIOS, disables
sound, selects no expansion cartridge, captures QuickTime video, and sends SIGINT
for a clean exit/autosave. It makes `frame.png` (640×480), `capture.mp4`,
`mednafen.log`, `run.json`, and `emulator_state/mcs/*.mca`.

Mednafen records Saturn's changing horizontal formats into a 10560×480 video
canvas in this configuration. FFmpeg normalizes it to 640×480 for viewing. These
are captured emulator pixels, not a generated illustration. The large intermediate
MOV is removed after successful conversion unless `--keep-movie` is specified.

The unmodified sample was actually booted for 18 seconds, produced its expected
square/frame display, exited 0 after SIGINT, and saved an autosave. Its records
under `logs/stock_*` are explicitly environment validation only. The native-helper
diagnostic needs its own separately captured output.

## Read the diagnostic result buffer

Find the result symbol's address in the diagnostic ELF, then read only the
corresponding bytes from the captured autosave:

```bash
readelf -sW /path/to/native_probe/game.elf
python read_state_memory.py /path/to/run01/emulator_state/mcs/game.HASH.mca \
  --address 0x06000000 --size 0x40 --output /path/to/result_memory.json
```

Replace the example address and size with the actual result-buffer range. The
reader validates the autosave header and section/field lengths. The MAIN fields
`WorkRAMH` and `WorkRAML` are serialized as little-endian 16-bit words. Adjacent
bytes are swapped to recover the SH-2 big-endian view. This transformation was
verified against compiled program bytes at `0x06004000` in the sample autosave.
The output includes selected bytes, big-endian 32-bit words, and hashes. It does
not modify the state or emulate any game code.

## Limits

These checks establish CD image creation and actual emulator execution. They do
not prove operation on a physical Saturn or MODE device. Sound is disabled and
Mednafen reports its default data-only CPU cache emulation. The supplied full-game
ROM archive remains truncated; these environment checks do not repair that input.
