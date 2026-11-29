#!/usr/bin/env python3
"""Recompile legacy profiles in isolation; never replace live payloads."""
from pathlib import Path
import argparse
import hashlib
import json
import subprocess

HERE = Path(__file__).resolve().parent
BOOT = HERE.parents[1]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", type=Path,
                        default=Path("/tmp/tecmo_port_artifacts/input_order_frozen"))
    args = parser.parse_args()
    baseline = args.baseline.resolve()
    report = json.loads((baseline / "build_report.json").read_text())
    output = HERE / "legacy_regression_build"
    output.mkdir(exist_ok=True)
    compile_old = next(c for c in report["commands"] if "-c" in c and str(BOOT / "kernel.c") in c)
    link_old = next(c for c in report["commands"] if "-nostdlib" in c and c[-1] == str(BOOT / "build/kernel.elf"))
    cc = compile_old[0]
    objcopy = next(c[0] for c in report["commands"] if "binary" in c)
    frozen = {n: sha(BOOT / n) for n in ["game.bin", "build/kernel.bin", "payload_manifest.json"]}
    commands = []

    def run(command, expected_failure=False):
        result = subprocess.run(command, cwd=BOOT, capture_output=True, text=True)
        commands.append({"argv": command, "returncode": result.returncode,
                         "diagnostics": result.stdout + result.stderr})
        if expected_failure:
            assert result.returncode != 0 and "Resident code/data/scratch overlaps private STV window" in result.stderr
        else:
            assert result.returncode == 0 and "warning:" not in result.stderr.lower(), result.stdout + result.stderr

    def compile_kernel(name, source, defaults=False, full=False):
        command = [str(source) if p == str(BOOT / "kernel.c") else
                   str(output / (name + ".o")) if p == str(BOOT / "build/kernel.o") else p
                   for p in compile_old]
        if defaults:
            command = [p.split("=", 1)[0] + "=0" if p.startswith("-DTWC_") and "NATIVE_REGION_WORD" not in p else p
                       for p in command]
        if full:
            command = ["-DTWC_TIMING_BEGIN=0" if p.startswith("-DTWC_TIMING_BEGIN=") else p for p in command]
            command.insert(command.index("-c"), "-DTWC_TIMING_FULL=1")
        command.insert(command.index("-c"), "-I" + str(BOOT))
        run(command)

    base_names = {"backend_twc_cd_reader.o", "backend_twc_cd_hw.o", "handoff_twc_retail_handoff.o",
                  "services_twc_stv_leaves.o", "services_twc_stv_config.o", "trap_stubs.o",
                  "common_twc_smpc.o", "common_twc_be.o"}

    def link_kernel(name, defaults=False, overflow=False):
        command = []
        for part in link_old:
            if part == str(BOOT / "build/kernel.o"):
                command.append(str(output / (name + ".o")))
            elif part.endswith(".o"):
                if not defaults or Path(part).name in base_names:
                    command.append(str(baseline / "build" / Path(part).name))
            elif part == str(BOOT / "build/kernel.elf"):
                command.append(str(output / (name + ".elf")))
            elif part.startswith("-Wl,-Map,"):
                command.append("-Wl,-Map," + str(output / (name + ".map")))
            else:
                command.append(part)
        run(command, expected_failure=overflow)
        if not overflow:
            run([objcopy, "-O", "binary", str(output / (name + ".elf")), str(output / (name + ".bin"))])

    compile_kernel("begin_legacy", BOOT / "kernel.c")
    link_kernel("begin_legacy")
    compile_kernel("default_before", baseline / "kernel.c", defaults=True)
    link_kernel("default_before", defaults=True)
    compile_kernel("default_after", BOOT / "kernel.c", defaults=True)
    link_kernel("default_after", defaults=True)
    compile_kernel("full_without_space", BOOT / "kernel.c", full=True)
    link_kernel("full_without_space", overflow=True)
    run([cc, "-m2", "-mb", "-c", str(BOOT / "transition.s"), "-o", str(output / "transition.o")])
    run([cc, "-m2", "-mb", "-nostdlib", "-Wl,-T," + str(BOOT / "transition.ld"),
         str(output / "transition.o"), "-o", str(output / "transition.elf")])
    run([objcopy, "-O", "binary", str(output / "transition.elf"), str(output / "transition.bin")])
    checks = {
        "timing_begin_kernel_identical": sha(output / "begin_legacy.bin") == sha(baseline / "build/kernel.bin") ==
            "78ed6d24bf4f8175a36fb96a79da35c4a3dc293c82706bf1e703c36697445493",
        "default_kernel_identical": (output / "default_before.bin").read_bytes() == (output / "default_after.bin").read_bytes(),
        "legacy_transition_identical": sha(output / "transition.bin") == sha(baseline / "build/transition.bin") ==
            "ed6919a726e5d4b3220df67ba37becab9ad243f20ff392a61547eb579fdf438a",
        "oversized_full_profile_rejected_by_linker": any(c["returncode"] != 0 for c in commands),
        "live_payloads_unchanged": frozen == {n: sha(BOOT / n) for n in frozen},
    }
    assert all(checks.values()), checks
    result = {"schema": 1, "passed": True, "checks": checks, "baseline": str(baseline),
              "live_hashes_before_and_after": frozen, "commands": commands,
              "outputs": {n: {"bytes": (output / n).stat().st_size, "sha256": sha(output / n)}
                          for n in ["begin_legacy.bin", "default_before.bin", "default_after.bin", "transition.bin"]},
              "image_generated": False, "emulator_execution": False}
    (HERE / "legacy_profile_verification.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({"passed": True, "checks": checks, "outputs": result["outputs"]}, indent=2))


if __name__ == "__main__":
    main()
