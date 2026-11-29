# Fresh-clone recovery audit

Audited 2026-11-29. Scope: the authored build and verification sources for
`native_cd_r03/runtime` and `native_cd_r03/original_boot`, plus their required
metadata. The game chips, BIOS files, SDK, emulator, generated game resources,
disc images and emulator states must be supplied or regenerated locally.

## Result and evidence boundary

The current source layout supports reconstruction without the old absolute
workspace path, provided the dependencies and preparation steps below are kept.
This audit is a source/dependency inspection, **not a new clean-clone build or
emulator run**. Existing recorded runs remain separate execution evidence.

The local `repository_export` staging tree was inspected read-only. All 23
critical script/metadata inputs checked were present; 28 relevant Python files
parsed successfully. No `/workspace/` or `/tmp/` path was embedded in the active
runtime, original-boot, asset-tool, CD-environment or verification source files
checked. Historical JSON/log paths describe the old run and are not portable
commands. The final pushed commit must be checked against this staging result.

The SDK's installed engine/common inputs were compared with the pinned supplied
ZIP: **147 source/build files matched, with no changed or missing files**. No
unrecorded SDK source patch was found. GCC, assembler and compiler helper
executable permissions are present in the ZIP and preserved by `setup_sdk.py`.

The newly staged `tools/prepare_local.py --verify-only` was also executed against
the complete supplied ZIP, SDK ZIP, AppImage and retail BIOS. All five chip
SHA-256 identities and all three supplied dependency hashes passed. That run
made no changes and did not build assets or a disc.

## Required local inputs

Use a Linux x86-64 environment compatible with the supplied tool executables.
The recipes use Python 3.10 or newer, GNU Make, host `cc`/`c++` with C++17,
Python pip, and PyCdlib 1.22.0. Host binutils (`readelf`) are useful for the
component checks. FFmpeg/ffprobe are needed only for video capture; Pillow is
needed only for optional decoded-image previews. ASan/UBSan runtime support is
needed for the optional `verify_exports.py` sanitizer replay.

| Input | Required identity or role |
| --- | --- |
| JoEngine 2026.7 ZIP | SHA-256 `f3e6de2bb77660daa87d77068de1f6335a96b367373b8c76a302d1b371b46532`; enforced by `setup_sdk.py` |
| `epr20819.24` | 1,048,576 bytes; SHA-256 `01fffeb510af9b3d37ff0c702f91f12562096a091a81e8afe1cef30f5dec7f2c`; enforced by both program preparers |
| `mpr20821.12` | 4,194,304 bytes; SHA-1 `5fcaf4257f3639cb3aa407d2936f616499a09d97` |
| `mpr20822.13` | 4,194,304 bytes; SHA-1 `d5689ac8aad63509febe9aa4077351be09b2d8d4` |
| `mpr20823.14` | 4,194,304 bytes; SHA-1 `c387d03ba27580c62ac0bf780915fdf41552df6f` |
| `mpr20824.15` | 4,194,304 bytes; SHA-1 `310961a5f114fea8938a3f514dffd5231e910a5a` |
| Supplied Mednafen 1.32.1 AppImage | 24,208,213 bytes; SHA-256 `954e3b0038b5cc7bd1ca1dd0717075d07e0f0f2f97e82c693f728925589069c1` |
| Retail Saturn USA/EU BIOS used for captures | 524,288 bytes; SHA-256 `96e106f740ab448cf89f0dd49dfbac7fe5391cb6bd6e14ad5e3061c13330266f` |

The asset exporter also verifies each MPR's CRC32. The separate World Soccer
program is not an accepted substitute. A complete set of verified loose chips
is enough; the earlier damaged ZIP and duplicate replacement ZIPs are not build
dependencies. `intake_r02/verify_new_inputs.py` is a historical intake comparison
that expects those specifically named archives, not a generic extraction tool.

The JP ST-V BIOS is **not required to compile or execute these two discs**.
It is required only to repeat the source-contract audits of BIOS-derived
services. Those audits default to
`native_cd_r03/private_stv_reference/epr-20091.ic8`; its raw SHA-1 is
`eff0f54c70bce05ff3a289bf30b1027e1c8cd117`. Keep it private and use the relevant
`--bios` override where supported. The retail BIOS is the emulator boot input.

## Build recipe

The repository now provides `tools/prepare_local.py` to verify a complete game
ZIP, extract exactly the five accepted chips, set up the supplied SDK/emulator,
generate all 234 asset spans and prepare the runtime/direct-CD importer files
and resource copies. After creating a venv and installing PyCdlib as shown
below, the ZIP-based preparation command is:

```sh
python tools/prepare_local.py \
  --rom-zip /absolute/path/to/complete-twcup98.zip \
  --sdk-archive /absolute/path/to/joengine-2026.7.zip \
  --appimage /absolute/path/to/Mednafen-1.32.1.AppImage \
  --bios /absolute/path/to/mpr-17933.bin
```

Use `--verify-only` for a read-only identity check. For an existing SDK setup,
omit both SDK/AppImage arguments together. The helper writes the accepted loose
chips to `intake_r02/recovered`, so the later original-boot build can use its
default EPR path. Optional ST-V BIOS extraction is only for research audits.
The lower-level recipe below also works when verified loose chips are supplied
directly, and makes each generation dependency explicit.

Run from the clone's repository root. The paths assigned below are placeholders
for separately supplied files. Use **absolute** paths for `TWC_CHIPS`,
`TWC_SDK_ZIP`, `TWC_APPIMAGE` and `TWC_RETAIL_BIOS`. A path without spaces is the
tested SDK/repository arrangement.

```sh
TWC_CHIPS=/absolute/path/to/verified-chips
TWC_SDK_ZIP=/absolute/path/to/joengine-2026.7.zip
TWC_APPIMAGE=/absolute/path/to/Mednafen-1.32.1.AppImage
TWC_RETAIL_BIOS=/absolute/path/to/mpr-17933.bin

python3 -m venv .venv
. .venv/bin/activate
python -m pip install --target ./cd_environment/python_deps pycdlib==1.22.0
python cd_environment/setup_sdk.py --archive "$TWC_SDK_ZIP" --appimage "$TWC_APPIMAGE"
export JO_SDK_DIR="$PWD/cd_environment/sdk/joengine-2026.7"

python native_cd_r03/asset_tools/export_assets.py \
  --chips "$TWC_CHIPS" \
  --catalog intake_r02/catalog/catalog.json \
  --all-files
```

`export_assets.py` builds the host decoder from the vendored, licensed C++
sources. It generates the three protected-reader outputs, their hashes, and
`assets/filesystem/` containing all 234 bounded catalog spans. The other 231
spans remain unchanged CPU-order data; this does not classify their later use.
The complete generated asset directory is needed by `original_boot`.

### Verified resource-runtime milestone

```sh
python native_cd_r03/runtime/prepare_importers.py "$TWC_CHIPS/epr20819.24"
cp native_cd_r03/assets/TECMO.DAT native_cd_r03/runtime/cd/TECMO.DAT
cp native_cd_r03/assets/TITLE_W.BIN native_cd_r03/runtime/cd/TITLE_W.BIN
python - <<'PY'
from pathlib import Path
cd = Path('native_cd_r03/runtime/cd')
for name in ('ABS.TXT', 'BIB.TXT', 'CPY.TXT'):
    (cd / name).write_text('TWC98 R03 original-resource diagnostic.\n')
PY
python cd_environment/build_project.py native_cd_r03/runtime
python native_cd_r03/tools/verify_disc.py native_cd_r03/runtime \
  --output native_cd_r03/runtime/disc_verification.json
```

The importer preparer regenerates `import_blob_constants.h`,
`import_manifest.json`, and private `PALIMP.BIN`/`TEXIMP.BIN` slices. The two
asset-copy commands are necessary: neither the runtime makefile nor
`prepare_importers.py` copies the decoded resources. The three text metadata
files were omitted from the inspected export staging tree, so this recipe
recreates them. Changing their wording changes the mastered image hash, not
the game/importer data. Do not copy a historical `game.elf` or `cd/0.bin` into
this source-only recovery.

### Original-entry development disc

The current experiment with reset, original table/sound adapters, fresh native
input policy and private volatile backup is built with:

```sh
python native_cd_r03/original_boot/build_original.py \
  --epr "$TWC_CHIPS/epr20819.24" \
  --retail-handoff --game-adapters --native-input --native-backup \
  --region-word 0x4000
```

The build compiles the freestanding resident kernel and transition, regenerates
the patched private program and all CD files, creates `payload_generated.h`,
links the Jo bootstrap, masters the disc and runs the independent disc checks.
It uses copies of the audited components under `original_boot/backend`,
`handoff`, `services`, `adapters`, `input` and `backup`. Keep those copies; a
change to their research originals does not automatically update the build.

Omitting `--native-backup` selects the input-enabled experiment corresponding
to the run03 feature set. Omitting all switches intentionally traps first at
service `0x628`. Flags alone do not reconstruct a historical binary if source
changed later: pair historical evidence with the corresponding frozen source,
manifest and image hashes. The current build does not establish a completed
game, working audio, or a physical Saturn/MODE test.

## Repeat execution and inspect the result

Use a new evidence directory on every run, and never rebuild an image while
Mednafen reads it. The supplied AppImage extracts `AppDir/AppRun`; pass that
path explicitly because `run_headless.py` still defaults to
`squashfs-root/AppRun`. The existing workspace's compatibility symlink is not
created by `setup_sdk.py` and is not a clone dependency.

State-only original-entry capture avoids the large intermediate movie:

```sh
python native_cd_r03/tools/run_state.py native_cd_r03/original_boot/game.cue \
  --bios "$TWC_RETAIL_BIOS" \
  --mednafen "$PWD/cd_environment/mednafen/AppDir/AppRun" \
  --out-dir native_cd_r03/original_boot/evidence/recovery01 --seconds 20
python - <<'PY'
from pathlib import Path
import subprocess, sys
out = Path('native_cd_r03/original_boot/evidence/recovery01')
saves = list((out / 'emulator_state').rglob('*.mca'))
assert len(saves) == 1, saves
subprocess.run([sys.executable, 'native_cd_r03/original_boot/inspect_state.py',
    str(saves[0]), '--manifest', 'native_cd_r03/original_boot/payload_manifest.json',
    '--output', str(out / 'observed.json')], check=True)
PY
```

For the resource runtime, use `cd_environment/run_headless.py` with the same
explicit BIOS/emulator arguments, its `runtime/game.cue`, a fresh output
directory, and `--seconds 30`. Then run
`native_cd_r03/tools/verify_runtime.py STATE --project native_cd_r03/runtime
--assets native_cd_r03/assets --output RESULT.json`, replacing `STATE` with the
new `.mca` path. The runtime verifier compares actual RAM, CRAM and VDP1 bytes
with the generated originals. `inspect_state.py` only decodes observations; it
does not assert the original game passed. Both runners disable sound and use
Mednafen with no expansion cartridge.

## Source and metadata that must survive export

| Required item | Why it matters |
| --- | --- |
| `intake_r02/catalog/catalog.json` | Required by the asset exporter. Preserve this pinned metadata; SHA-256 `356977d07ac9d7125b23aa8e4c22b27e5e5157c421a9099df436f9e9f259193e`. It can also be regenerated by `cd_analysis/catalog_audit.py --rom-dir ABSOLUTE_CHIP_DIR --output-dir intake_r02/catalog`, using `research_hw/manifest.json`. The disassembler and Sega billboard archive add optional historical audit outputs, not required catalog data. |
| `asset_tools/stv_services/patch_manifest.json` | Required independent-subset check in `prepare_payload.py`. Regenerable by `audit_patch_sites.py --epr ABSOLUTE_EPR`. |
| `original_boot/adapters/adapter_contract.json` and `table_hashes.h` | Required by `--game-adapters`. The research generator writes to `boot_analysis/game_adapters`, so regenerating it does not refresh the integration copies automatically. |
| `asset_tools/vendor/native_crypt5881.{cpp,hpp}` and notices | Required host decoder and its preserved third-party license/provenance. |
| `cd_environment/bin/mkisofs` | Authored PyCdlib adapter; it has no suffix and can be accidentally omitted by extension-only export filters. `setup_sdk.py` restores its executable bit. |
| `cd_environment/audit_disc.py` | Imported by `native_cd_r03/tools/verify_disc.py` for ECC/EDC checks and PyCdlib access. |
| `cd_environment/read_state_memory.py` and `run_headless.py` | Imported by state inspection/capture tools, even when no video is requested. |
| `original_boot/report_schema.json`, runtime schema and manifests | Decode versioned evidence with the correct linked symbol addresses. |

## Remaining portability and reproducibility limits

- The makefiles' direct relative SDK defaults assume the documented directory
  layout. `build_project.py` passes resolved SDK/compiler paths and serializes
  shared Jo objects. `build_original.py` does not resolve an overridden
  `JO_SDK_DIR` or `--epr` before subprocesses change directory; use absolute
  overrides as shown.
- `assets/` and `assets/filesystem/` have fixed repository-relative locations in
  `prepare_payload.py`. An exporter `--out` override must still be staged there
  before building original_boot. For the normal recipe, do not override it.
- Some optional audit helpers hardcode the conventional local chip/BIOS/SDK
  subdirectories and invoke `python`. A venv supplies the Python alias. They are
  not prerequisites of the two disc builds; document their private paths when
  replaying research.
- ISO filesystem timestamps are not pinned by the PyCdlib adapter. The new
  image's whole-file hash can differ from a historical image even with identical
  program and asset payloads. Assess new `disc_verification.json`, generated
  payload hashes and fresh execution; do not promise byte-for-byte disc
  reproducibility.
- The SDK and AppImage are deliberately external. `setup_sdk.py` rejects a
  different SDK ZIP, but does not currently hash-gate the AppImage. The exact
  identities above document the audited combination. Other versions require
  their own verification.
- The old `cd_environment/README.md` ends with a historical note about a
  truncated game archive. That is not the current input status: all five chips
  in the present build recipe were later verified from the complete input.

No generated game/BIOS bytes, compiler binaries, emulator binaries, game disc
images or emulator states are needed in Git to retain the authored work.
They remain external inputs or reproducible private outputs. A true fresh-clone
build and capture is the next integration gate after the source-only commit.
