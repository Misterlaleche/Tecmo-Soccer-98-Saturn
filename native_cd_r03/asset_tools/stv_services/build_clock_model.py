#!/usr/bin/env python3
"""Verify host arithmetic and freestanding SH2 link of the clock subroutine."""
import hashlib
import json
import subprocess
from pathlib import Path
from test_contract import elf_sections


def main():
    here = Path(__file__).resolve().parent
    workspace = here.parents[2]
    sdk = workspace / "cd_environment/sdk/joengine-2026.7"
    build = here / "build"
    build.mkdir(exist_ok=True)
    source = here / "twc_stv_clock.c"
    test = build / "test_clock"
    subprocess.run(["cc", "-std=c99", "-O2", "-Wall", "-Wextra", "-Werror",
                    str(here / "test_clock.c"), str(source), "-o", str(test)], check=True)
    tested = subprocess.run([str(test)], capture_output=True, text=True, check=True)
    obj, elf = build / "twc_stv_clock.o", build / "clock_contract.elf"
    gcc = sdk / "Compiler/LINUX/bin/sh-none-elf-gcc-8.2.0"
    bindir = sdk / "Compiler/LINUX/sh-none-elf/bin"
    common = [str(gcc), "-B" + str(bindir) + "/", "-m2", "-mb"]
    subprocess.run(common + ["-Os", "-std=c99", "-ffreestanding", "-fno-builtin",
                             "-fno-common", "-fno-unwind-tables", "-fno-asynchronous-unwind-tables",
                             "-Wall", "-Wextra", "-Werror", "-c", str(source), "-o", str(obj)], check=True)
    subprocess.run(common + ["-nostdlib", "-Wl,-T," + str(here / "clock_contract.ld"),
                             "-Wl,-Map," + str(build / "clock_contract.map"),
                             str(obj), "-o", str(elf)], check=True)
    sections, symbols = elf_sections(elf)
    assert not [name for name, (_, _, ndx) in symbols.items() if name and ndx == 0]
    assert not any(sec[1] in (4, 9) and sec[5] for sec, _ in sections.values())
    text_size = sum(sec[5] for sec, _ in sections.values() if sec[2] & 4)
    report = {
        "status": "passed", "host_test": tested.stdout.strip(),
        "guarded_steps": 720000, "initial_state_scenarios": 72,
        "reference": "64-bit closed-form positive signed-threshold crossing count, with saturating counter",
        "native_text_bytes": text_size, "undefined_symbols": 0, "relocations": 0,
        "elf_sha256": hashlib.sha256(elf.read_bytes()).hexdigest(),
        "slot610_replacement": False, "initial_state_supplied": False,
        "limits": ["The arithmetic subroutine is only one part of full slot610.",
                   "Native SH2 compiled and linked but not executed by this test.",
                   "The return value and C ABI are an explicit new helper interface, not the original BIOS entry ABI."]
    }
    (here / "clock_verification.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
