#!/usr/bin/env python3
"""Isolated link of the measured boot split plus existing full688 reference.

No production flag/report/preparer is changed. This link is not a release.
"""
from pathlib import Path
import hashlib
import importlib.util
import json
import subprocess

HERE = Path(__file__).resolve().parent
BOOT = HERE.parents[1]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    report = json.loads((HERE / "measurement.json").read_text())
    build = HERE / "full_timing_build"; build.mkdir(exist_ok=True)
    frozen = {n: sha(BOOT / n) for n in ["game.bin", "build/kernel.bin", "payload_manifest.json"]}
    full = BOOT / "prototypes/full_timing_build/kernel.c"
    source = full.read_text()
    assert source.count('section(".text.entry")') == 1
    assert "(u32)&full_timing_service" in source
    (build / "kernel_copy.c").write_text(source.replace('section(".text.entry")', 'section(".text.boot")'))
    cc = report["commands"][0][0]
    compile_cmd = [str(build / "kernel_copy.c") if a == str(HERE / "build/kernel_boot_copy.c") else
                   str(build / "kernel.o") if a == str(HERE / "build/kernel.o") else a
                   for a in report["commands"][0]]
    link = next(c for c in report["commands"] if "-nostdlib" in c)
    replacements = {str(HERE / "build/kernel.o"): str(build / "kernel.o"),
                    str(HERE / "build/combined.elf"): str(build / "combined.elf"),
                    "-Wl,-Map," + str(HERE / "build/combined.map"):
                    "-Wl,-Map," + str(build / "combined.map")}
    link = [replacements.get(a, a) for a in link]
    commands = [compile_cmd, link]
    for command in commands:
        run = subprocess.run(command, cwd=HERE, capture_output=True, text=True)
        if run.returncode or "warning:" in run.stderr.lower():
            raise RuntimeError(run.stdout + run.stderr)
    for original in report["commands"]:
        if "-O" in original and "binary" in original:
            command = [a.replace(str(HERE / "build"), str(build)) for a in original]
            run = subprocess.run(command, cwd=HERE, capture_output=True, text=True)
            if run.returncode:
                raise RuntimeError(run.stdout + run.stderr)
            commands.append(command)
    spec = importlib.util.spec_from_file_location("prepare", BOOT / "prepare_payload.py")
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    symbols = module.elf_symbols(build / "combined.elf")
    end = symbols["_kernel_end"]["address"]
    assert end <= 0x06003d00
    assert symbols["_twc_kernel_entry"]["address"] == 0x06000d00
    assert symbols["_twc_kernel_boot"]["address"] == 0x002ff054
    assert symbols["_twc_stv_window"]["address"] == 0x06003d00
    assert "_twc_timing_begin" not in symbols
    assert frozen == {n: sha(BOOT / n) for n in frozen}
    result = {
        "schema": 1, "link_passed": True,
        "resident_end": hex(end), "free_resident_bytes": 0x06003d00 - end,
        "resident_initialized_bytes": (build / "kernel.bin").stat().st_size,
        "transfer_bytes": (build / "transfer.bin").stat().st_size,
        "incremental_vs_boot_split_only": end - int(report["resident_end"], 16),
        "full_service_functions": {n: symbols[n] for n in ["_full_timing_service", "_twc_backup_timing", "_add_stat"]},
        "fallback_trap_retained": symbols["_twc_trap_688"],
        "begin_only_function_discarded": True,
        "full_selectors": ["00", "01", "10", "11", "20", "21"],
        "record_start_not_added": True,
        "high_ram_entry": "0x06000d00", "private_window": ["0x06003d00", "0x06004000"],
        "image_generated": False, "emulator_execution": False,
        "not_integrated": True,
        "flags_limit": "This footprint link reuses the existing measurement wrapper under the old compile selection; a real --timing-full integration and manifest checks are still required.",
        "frozen_inputs_unchanged": True, "frozen_input_hashes": frozen,
        "measurement_source_sha256": sha(full),
        "kernel_sha256": sha(build / "kernel.bin"), "transfer_sha256": sha(build / "transfer.bin"),
        "commands": commands,
    }
    (HERE / "full_timing_measurement.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({k:result[k] for k in ["link_passed", "resident_end", "free_resident_bytes", "resident_initialized_bytes", "transfer_bytes", "incremental_vs_boot_split_only", "full_service_functions"]}, indent=2))


if __name__ == "__main__":
    main()
