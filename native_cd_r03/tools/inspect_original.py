#!/usr/bin/env python3
"""Independently inspect an original-entry launcher's actual Mednafen state."""
from pathlib import Path
import argparse
import hashlib
import json
import struct
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "cd_environment"))
sys.path.insert(0, str(ROOT / "native_cd_r03"))
from read_state_memory import load_state, memory_bytes
from report_profile import REPORT_LAYOUTS, decode_report

NAMES = ("magic version bytes phase error trap_slot trap_return_pc trap_call_pc "
         "trap_sr trap_sp trap_gbr trap_vbr trap_r4 trap_r5 trap_r6 trap_r7 "
         "trap_r0 trap_r1 trap_r2 trap_r3 original_entry reset_enabled reset_calls "
         "reset_result config634_enabled fs_init_calls fs_ready ordinary_reads "
         "protected_reads completed_reads log_sequence last_destination last_size "
         "last_lba last_fnv1a32 last_caller preserved_retail_before "
         "preserved_retail_before_original copied_program_fnv1a32 window_address "
         "window_bytes window_seed").split()

# v3 retains the fixed 168-byte prefix and one 40-byte file record. In its
# active RTC profile, trap_r0 is a rebase counter until a terminal trap replaces
# the register capture. Older archived states remain readable unchanged.


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("run_dir", type=Path)
    ap.add_argument("--build-dir", type=Path, required=True)
    ap.add_argument("--expect-slot", type=lambda x: int(x, 0))
    a = ap.parse_args()
    run = json.loads((a.run_dir / "run.json").read_text())
    manifest = json.loads((a.build_dir / "payload_manifest.json").read_text())
    saves = list((a.run_dir / "emulator_state").rglob("*.mca"))
    if len(saves) != 1:
        raise ValueError("Expected exactly one actual autosave")
    stored, _, fields, _ = load_state(saves[0])
    _, ram = memory_bytes(fields, "WorkRAMH")
    symbols = manifest["kernel_symbols"]

    def block(symbol, count):
        address = symbols[symbol]["address"] - 0x06000000
        return ram[address:address + count]

    report, profile = decode_report(block("_twc_kernel_report", symbols["_twc_kernel_report"]["bytes"]), manifest)
    records = []
    raw = block("_twc_kernel_report", report["bytes"])[168:]
    for index in range(len(raw) // 40):
        record = raw[index * 40:(index + 1) * 40]
        words = struct.unpack_from(">7I", record)
        if any(words):
            value = dict(zip(("caller", "destination", "file_bytes", "lba", "result", "fnv1a32", "kind"), words))
            value.update(index=index, name=record[28:40].split(b"\0", 1)[0].decode("ascii", "replace"))
            records.append(value)
    machine = {}
    for key in ("PC", "PR", "SR", "GBR", "VBR"):
        if ("SH2-M", key) in fields:
            machine[key] = int.from_bytes(fields[("SH2-M", key)][1], "little")
    if ("SH2-M", "R") in fields:
        machine["registers"] = list(struct.unpack("<16I", fields[("SH2-M", "R")][1]))

    checks = []
    def check(name, passed, detail=None):
        checks.append(dict(name=name, passed=bool(passed), detail=detail))

    check("clean actual emulator exit with unchanged inputs", run["exit_code"] == 0 and run["inputs_unchanged_during_run"])
    check("audited retail BIOS and no expansion cartridge", run["bios_sha256"] == "96e106f740ab448cf89f0dd49dfbac7fe5391cb6bd6e14ad5e3061c13330266f" and run["argv"][run["argv"].index("-ss.cart") + 1] == "none")
    check("autosave hash matches execution receipt", sha(stored) == run["autosaves"][0]["sha256"])
    image = a.build_dir / "game.bin"
    image_input = next(x for x in run["input_images_before_run"] if x["role"] == "CUE-referenced emulator input")
    check("frozen executed disc identity", image.exists() and sha(image.read_bytes()) == image_input["sha256"])
    check("resident report header and manifest profile agree", True, profile)
    kernel = (a.build_dir / "build/kernel.bin").read_bytes()
    check("kernel image identity", sha(kernel) == manifest["kernel_sha256"])
    check("entire live resident initialized image", ram[0xd00:0xd00 + len(kernel)] == kernel,
          {"bytes": len(kernel), "live_sha256": sha(ram[0xd00:0xd00 + len(kernel)])})
    check("original entry and full-copy checksum recorded", report["original_entry"] == 0x06004000 and report["copied_program_fnv1a32"] == int(manifest["program_fnv1a32"], 16))
    check("retail BIOS preserved before original entry", report["preserved_retail_before"] == report["preserved_retail_before_original"])
    check("private ST-V window address", report["window_address"] == 0x06003d00 and report["window_bytes"] == 0x300)
    patch_checks = []
    for patch in manifest["patches"]:
        off = patch["raw_offset"]
        if off >= 0x764d0:  # Original startup intentionally clears this region.
            continue
        if "replacement_hex" in patch:
            expected = bytes.fromhex(patch["replacement_hex"])
        elif "replacement_be32" in patch:
            expected = struct.pack(">I", patch["replacement_be32"])
        else:
            continue
        if patch.get("kind") == "console_resident_in_former_credit_renderers":
            # This section includes one explicit mutable64-byte state; only
            # that ABI block is excluded, never an arbitrary manifest range.
            console = manifest.get("console") or {}
            check("console persistent state ABI", console.get("abi") == 1 and
                  console.get("state_address") == 0x06009480 and console.get("state_bytes") == 64 and
                  ram[0x9480:0x9484] == b"TCC8" and ram[0x94b0:0x94b4] == b"\0\0\0\1")
            if off != 0x8e88 or len(expected) != 0x644:
                patch_checks.append(False)
            else:
                lo = symbols["_console_crt_mutable_start"]["address"] - 0x06000000
                hi = symbols["_console_crt_mutable_end"]["address"] - 0x06000000
                check("CRT mutable buffer extent", 0x8e8c <= lo < hi <= 0x9480 and hi-lo == 64)
                patch_checks.extend((ram[off:lo] == expected[:lo-off],
                                     ram[hi:0x9480] == expected[hi-off:0x5f8],
                                     ram[0x94c0:0x94cc] == expected[0x638:]))
        else:
            patch_checks.append(ram[off:off + len(expected)] == expected)
    check("all initialized-code patch bytes in live game", patch_checks and all(patch_checks), len(patch_checks))
    if a.expect_slot is not None:
        check("expected deliberate unknown-service stop", report["phase"] == 255 and report["error"] == 0 and report["trap_slot"] == a.expect_slot)
        check("original service call return address", report["trap_return_pc"] == report["trap_call_pc"] + 4 and 0x06004000 <= report["trap_call_pc"] < 0x060764d0)
    if report["reset_enabled"]:
        check("retail-compatible reset actually completed", report["reset_calls"] == 1 and report["reset_result"] == 0)
    if report["fs_ready"]:
        check("native independent filesystem init reached", report["fs_init_calls"] >= 1)
    if a.expect_slot == 0x06000628 and not report["reset_enabled"]:
        check("original high-RAM BSS clear", not any(ram[0x764d0:]))

    extras = dict(profile["observations"])
    for symbol, count in (("_twc_stv_call_counts", 4), ("_twc_cd_status", 14), ("_twc_game_adapter_report", 13)):
        if symbol in symbols:
            extras[symbol] = list(struct.unpack(f">{count}I", block(symbol, 4 * count)))
    result = dict(passed=all(c["passed"] for c in checks), checks=checks,
                  execution_receipt=str((a.run_dir / "run.json").resolve()),
                  build_manifest=str((a.build_dir / "payload_manifest.json").resolve()),
                  state_sha256=sha(stored), report=report, report_profile=profile, files=records, machine=machine, extras=extras,
                  scope="Independent verification of a bounded native original-entry execution. A deliberate service stop does not establish a playable port.")
    output = a.run_dir / "independent_validation.json"
    output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(dict(passed=result["passed"], checks=len(checks), failed=[c["name"] for c in checks if not c["passed"]],
                         report=str(output), slot=f"{report['trap_slot']:08x}", error=f"{report['error']:08x}",
                         phase=report["phase"], machine_pc=f"{machine.get('PC', 0):08x}", files=records)))
    raise SystemExit(0 if result["passed"] else 1)


if __name__ == "__main__":
    main()
