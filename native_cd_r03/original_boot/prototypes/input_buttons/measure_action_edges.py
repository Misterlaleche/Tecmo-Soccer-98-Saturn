#!/usr/bin/env python3
"""Test/measure expanded action-edge retention without changing a disc.

The linked kernel is a footprint probe only. It retains the old report version
and must not be run: a real integration must declare the new pending format.
"""
from pathlib import Path
import hashlib
import importlib.util
import json
import re
import resource
import subprocess

HERE = Path(__file__).resolve().parent
BOOT = HERE.parents[1]
ROOT = BOOT.parents[1]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(command, check=True):
    result = subprocess.run(command, cwd=HERE, capture_output=True, text=True,
                            preexec_fn=lambda: resource.setrlimit(resource.RLIMIT_CORE, (0, 0)))
    if check and result.returncode:
        raise RuntimeError(result.stdout + result.stderr)
    return result


def main():
    build = HERE / "build"
    build.mkdir(exist_ok=True)
    frozen_names = ["game.bin", "build/kernel.bin", "payload_manifest.json"]
    before = {name: sha(BOOT / name) for name in frozen_names}
    source = json.loads((BOOT / "build_report.json").read_text())
    manifest = json.loads((BOOT / "payload_manifest.json").read_text())
    host = ["cc", "-DTWC_START_EDGES_HOST_TEST", "-std=c99", "-O2",
            "-Wall", "-Wextra", "-Werror", "-I" + str(HERE),
            "-I" + str(BOOT / "input"), "-I" + str(BOOT / "common"),
            str(HERE / "twc_action_edges.c"), str(HERE / "test_action_edges.c"),
            str(BOOT / "input/twc_native_input.c"), str(BOOT / "common/twc_be.c"),
            "-o", str(build / "test_action_edges")]
    run(host)
    host_result = json.loads(run([str(build / "test_action_edges")]).stdout)

    # Repeat the failure against the actual unchanged START-only component.
    baseline = [str(BOOT / "start_edges/twc_start_edges.c")
                if arg == str(HERE / "twc_action_edges.c") else
                str(build / "baseline_test") if arg == str(build / "test_action_edges") else arg
                for arg in host]
    run(baseline)
    baseline_result = run([str(build / "baseline_test")], check=False)
    if baseline_result.returncode == 0:
        raise AssertionError("START-only baseline unexpectedly passes expanded action retention")

    compile_cmd = next(c for c in source["commands"] if "-S" in c and
                       str(BOOT / "start_edges/twc_start_edges.c") in c)
    compile_cmd = [str(HERE / "twc_action_edges.c")
                   if arg == str(BOOT / "start_edges/twc_start_edges.c") else
                   str(build / "generated.s") if arg == str(BOOT / "build/start_edges_generated.s") else arg
                   for arg in compile_cmd]
    run(compile_cmd)
    tail = BOOT / "start_edges/twc_start_edges_tail.s"
    (build / "combined.s").write_text((build / "generated.s").read_text() + "\n" + tail.read_text())
    assemble = [compile_cmd[0], "-m2", "-mb", "-c", str(build / "combined.s"),
                "-o", str(build / "start_edges.o")]
    run(assemble)
    original_link = next(c for c in source["commands"] if "-nostdlib" in c and
                         c[-1] == str(BOOT / "build/kernel.elf"))
    replacements = {str(BOOT / "build/start_edges.o"): str(build / "start_edges.o"),
                    str(BOOT / "build/kernel.elf"): str(build / "kernel.elf"),
                    "-Wl,-Map," + str(BOOT / "build/kernel.map"):
                    "-Wl,-Map," + str(build / "kernel.map")}
    link = [replacements.get(arg, arg) for arg in original_link]
    linked = run(link, check=False)
    text = (build / "kernel.map").read_text()
    end = int(re.search(r"^\s*(0x[0-9a-f]+)\s+_kernel_end\s*=", text, re.M).group(1), 16)
    fits = end <= 0x06003d00
    if (linked.returncode == 0) != fits:
        raise AssertionError(linked.stderr)
    if not fits and "Resident code/data/scratch overlaps private STV window" not in linked.stderr:
        raise AssertionError("Unexpected linker failure: " + linked.stderr)
    functions = {}
    for name in ("twc_start_edges_latch", "twc_start_edges_consume"):
        m = re.search(r"^\s*\.text\." + name + r"\s*\n?\s*(0x[0-9a-f]+)\s+(0x[0-9a-f]+)", text, re.M)
        functions[name] = {"address": m.group(1), "section_bytes": int(m.group(2), 16)}
    after = {name: sha(BOOT / name) for name in frozen_names}
    assert before == after
    result = {
        "schema": 1, "host_passed": host_result["passed"], "host": host_result,
        "old_start_only_rejected": baseline_result.returncode != 0,
        "baseline_exit_code": baseline_result.returncode,
        "baseline_failure": baseline_result.stderr.strip(),
        "fits_existing_reservation": fits, "link_exit_code": linked.returncode,
        "resident_end": f"0x{end:08x}", "remaining_resident_bytes": 0x06003d00 - end,
        "incremental_resident_bytes": end - manifest["kernel_symbols"]["_kernel_end"]["address"],
        "functions": functions, "new_bss_bytes": 0,
        "existing_pending_alias": "_twc_kernel_report+68",
        "proposed_pending_mask": "0x0f000f00",
        "proposed_profile_version": 5,
        "retained_buttons": ["P1/P2 A", "P1/P2 B", "P1/P2 C", "P1/P2 START"],
        "directions_and_other_snapshot_bits": "Preserved from the original snapshot, outside mask0x0f000f00",
        "native_press_word_addresses": ["0x06003e0c", "0x06003e14"],
        "consumer_game_word": "0x06077f6c",
        "native_emulator_or_hardware_execution": False,
        "image_generated": False, "measurement_kernel_must_not_execute": True,
        "frozen_inputs_unchanged": before == after, "frozen_input_hashes": before,
        "source_sha256": {n: sha(HERE / n) for n in ["twc_action_edges.c", "twc_action_edges.h", "test_action_edges.c"]},
        "tail_source_sha256": sha(tail),
        "commands": [host, baseline, compile_cmd, assemble, link],
        "limits": [
            "Only fresh edges are retained; same-button transitions before a snapshot coalesce.",
            "No order is retained between multiple different buttons during one loading interval.",
            "Delivery may occur in the next game state after a load; no context-expiry policy is implemented.",
            "Held-button and release words are not changed; direction repeat remains on the original path.",
            "A real integration must explicitly select version5; version4 uses a different pending representation."
        ]
    }
    (HERE / "measurement.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({k: v for k, v in result.items() if k not in ["commands", "source_sha256", "frozen_input_hashes"]}, indent=2))


if __name__ == "__main__":
    main()
