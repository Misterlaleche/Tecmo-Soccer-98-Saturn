#!/usr/bin/env python3
"""Build/test the production pad+610 bridge with the source-derived state core."""
import hashlib
import json
import subprocess
from pathlib import Path
from test_contract import elf_sections


def run(command, **kw):
    return subprocess.run([str(x) for x in command], check=True, **kw)


def main():
    here = Path(__file__).resolve().parent
    workspace = here.parents[2]
    native = workspace / "native_cd_r03/boot_analysis/native_input"
    sdk = workspace / "cd_environment/sdk/joengine-2026.7"
    build = here / "build"
    build.mkdir(exist_ok=True)
    host_flags = ["cc", "-std=c99", "-O2", "-Wall", "-Wextra", "-Werror"]
    run(host_flags + ["-DTWC_PAD_HOST_TEST", here / "test_pad.c", here / "twc_pad.c",
                      here / "twc_pad_hw.c", "-o", build / "test_pad"])
    pad_test = run([build / "test_pad"], capture_output=True, text=True).stdout.strip()
    run(host_flags + ["-I" + str(native), here / "test_bridge.c", here / "twc_pad.c",
                      here / "twc_stv_clock.c", here / "twc_stv_bridge.c",
                      native / "twc_native_input.c", "-o", build / "test_bridge"])
    bridge_test = run([build / "test_bridge"], capture_output=True, text=True).stdout.strip()

    sources = [here / f for f in ("twc_pad.c", "twc_pad_hw.c", "twc_pad_cpu.s",
                                  "twc_stv_clock.c", "twc_stv_bridge.c")]
    sources.append(native / "twc_native_input.c")
    common = [sdk / "Compiler/LINUX/bin/sh-none-elf-gcc-8.2.0",
              "-B" + str(sdk / "Compiler/LINUX/sh-none-elf/bin") + "/", "-m2", "-mb"]
    cflags = ["-Os", "-std=c99", "-ffreestanding", "-fno-builtin", "-fno-common",
              "-fno-tree-loop-distribute-patterns", "-fno-unwind-tables",
              "-fno-asynchronous-unwind-tables", "-Wall", "-Wextra", "-Werror"]
    objects = []
    source_records = []
    for source in sources:
        obj = build / (source.stem + ".o")
        run(common + (cflags if source.suffix == ".c" else []) +
            ["-I" + str(native), "-c", source, "-o", obj])
        objects.append(obj)
        source_records.append({"path": str(source.relative_to(workspace)),
                               "sha256": hashlib.sha256(source.read_bytes()).hexdigest()})
    elf = build / "bridge_contract.elf"
    run(common + ["-nostdlib", "-Wl,-T," + str(here / "bridge_contract.ld"),
                  "-Wl,-Map," + str(build / "bridge_contract.map"), *objects, "-o", elf])
    with (build / "bridge_readelf.txt").open("w") as out:
        run(["readelf", "-aW", elf], stdout=out)
    sections, symbols = elf_sections(elf)
    assert not [name for name, (_, _, ndx) in symbols.items() if name and ndx == 0]
    assert not any(sec[1] in (4, 9) and sec[5] for sec, _ in sections.values())
    text_bytes = sections[".text"][0][5]
    bss_bytes = sections[".bss"][0][5]
    assert symbols["_twc_jamma_mmio_shadow"][1] == 12
    report = {
        "status": "passed", "pad_host_test": pad_test, "bridge_host_test": bridge_test,
        "native_text_and_constants_bytes": text_bytes, "native_owned_bss_bytes": bss_bytes,
        "caller_input_state_bytes": 88, "caller_frame_state_bytes": 48,
        "combined_bytes_before_link_alignment": text_bytes + bss_bytes + 88 + 48,
        "undefined_symbols": 0, "relocations": 0,
        "elf_sha256": hashlib.sha256(elf.read_bytes()).hexdigest(),
        "sources": source_records,
        "clock_owner": "TwcStvFrameState.clock_counter; must be shared with640/688",
        "shadow": "12-byte twc_jamma_mmio_shadow; initFF, update offsets0/2/4/8/10",
        "limits": ["Native code compiled/linked; this verification does not execute it on Saturn or an emulator.",
                   "Standard digital pads only; direct-port/SMPC coexistence still needs runtime validation.",
                   "Full kernel linking, first-entry wrapper and literal629ac patch are separate integration work.",
                   "Fresh volatile home-console profile; physical arcade/Saturn backup and cabinet output writes are intentionally absent."]
    }
    (here / "bridge_verification.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
