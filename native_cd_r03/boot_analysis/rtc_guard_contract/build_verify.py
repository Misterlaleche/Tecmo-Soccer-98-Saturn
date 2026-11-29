#!/usr/bin/env python3
"""Build/test the RTC observation adapter without changing a game or disc image."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
EPR_SHA256 = "01fffeb510af9b3d37ff0c702f91f12562096a091a81e8afe1cef30f5dec7f2c"


def run(command):
    process = subprocess.run(command, cwd=HERE, capture_output=True, text=True)
    if process.returncode:
        raise RuntimeError(process.stdout + process.stderr)
    return process.stdout


def sha(data):
    return hashlib.sha256(data).hexdigest()


def elf_sections_and_undefined(data):
    if data[:7] != b"\x7fELF\x01\x02\x01":
        raise ValueError("Expected a big-endian ELF32 object")
    h = struct.unpack_from(">16sHHIIIIIHHHHHH", data)
    if h[2] != 42:
        raise ValueError("Expected a SuperH ELF object")
    rows = [struct.unpack_from(">10I", data, h[6] + i * h[11])
            for i in range(h[12])]
    st = rows[h[13]]
    names = data[st[4]:st[4] + st[5]]
    sections, undefined = [], []
    for row in rows:
        name = names[row[0]:].split(b"\0", 1)[0].decode()
        if row[2] & 2:
            sections.append({"name": name, "bytes": row[5],
                             "nobits": row[1] == 8, "flags": row[2]})
        if row[1] == 2:
            strings = rows[row[6]]
            symbols = data[strings[4]:strings[4] + strings[5]]
            for pos in range(row[4], row[4] + row[5], row[9]):
                sn, _, _, _, _, ndx = struct.unpack_from(">IIIBBH", data, pos)
                if sn and ndx == 0:
                    undefined.append(symbols[sn:].split(b"\0", 1)[0].decode())
    return sections, undefined


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cc", default="cc")
    parser.add_argument("--sh-cc", type=Path, default=ROOT /
                        "cd_environment/sdk/joengine-2026.7/Compiler/LINUX/bin/sh-none-elf-gcc-8.2.0")
    parser.add_argument("--epr", type=Path, default=ROOT / "intake_r02/recovered/epr20819.24")
    parser.add_argument("--output", type=Path, default=HERE / "verification.json")
    args = parser.parse_args()
    build = HERE / "build"
    build.mkdir(exist_ok=True)
    host_command = [args.cc, "-DTWC_RTC_GUARD_HOST_TEST", "-std=c99", "-O2",
                    "-Wall", "-Wextra", "-Werror", "twc_rtc_guard.c", "test_rtc_guard.c",
                    "-o", "build/test_rtc_guard"]
    run(host_command)
    host = json.loads(run([str(build / "test_rtc_guard")]))
    if not host.get("passed"):
        raise ValueError("Host contract tests failed")
    command = [str(args.sh_cc), "-m2", "-mb", "-Os", "-std=gnu99",
               "-ffreestanding", "-fno-builtin", "-fno-common", "-fno-pic",
               "-fno-tree-loop-distribute-patterns", "-ffunction-sections", "-fdata-sections",
               "-fno-unwind-tables", "-fno-asynchronous-unwind-tables",
               "-Wall", "-Wextra", "-Wshadow", "-Werror", "-fstack-usage",
               "-c", "twc_rtc_guard.c", "-o", "build/twc_rtc_guard.o"]
    run(command)
    obj = (build / "twc_rtc_guard.o").read_bytes()
    sections, undefined = elf_sections_and_undefined(obj)
    if undefined:
        raise ValueError("Unexpected external functions: " + repr(undefined))
    text_bytes = sum(s["bytes"] for s in sections if not s["nobits"])
    bss_bytes = sum(s["bytes"] for s in sections if s["nobits"])
    trace_bytes = sum(s["bytes"] for s in sections if s["name"] in
                      (".text.frame_matches", ".text.twc_rtc_guard_begin"))
    raw = args.epr.read_bytes()
    if len(raw) != 0x100000 or sha(raw) != EPR_SHA256:
        raise ValueError("Program identity mismatch")
    if raw[0x64ff8:0x65000].hex() != "060c4c00060c4800":
        raise ValueError("Guard process stack bounds changed")
    if raw[0x36bca:0x36bd4].hex() != "d53a490b6453afdb0009":
        raise ValueError("Original rejected branch changed")
    ranges = {
        "rtc_guard_entry_and_predicate": [0x36b78, 0x36bd4],
        "cooperative_scheduler": [0x53e0, 0x5442],
        "coroutine_resume_and_yield": [0x5600, 0x5684],
        "guard_stack_top_and_lower_bound": [0x64ff8, 0x65000],
        "smpc_rtc_status_copy": [0x628bc, 0x628d6],
    }
    provenance = {
        "source": "user-supplied, hash-verified epr20819.24; no game bytes embedded here",
        "file_bytes": len(raw), "sha256": sha(raw),
        "sha1": hashlib.sha1(raw).hexdigest(),
        "file_byte_order": "CPU big endian", "runtime_pc_bias": "0x06000000",
        "raw_ranges": {k: {"start": lo, "end_exclusive": hi,
                            "sha256": sha(raw[lo:hi])} for k, (lo, hi) in ranges.items()},
        "fixed_addresses": {
            "tcb": "0x06078108", "expected_status": "0x0080",
            "expected_saved_sp": "0x060c4be0", "expected_entry": "0x06036b78",
            "expected_stack_lower_bound": "0x060c4800", "saved_pr": "0x06036b9a",
            "saved_r14": "0x0607651c", "saved_r13_write_address": "0x060c4be8",
            "rtc_pointer_value": "0x0605e15c", "rtc_seconds": "0x0605e162"},
        "source_path_argument": "../rtc_guard/CAUSAL_REVIEW.md",
        "prior_actual_trace": {
            "run": "original_boot/evidence/run08", "previous_bcd": "0x45",
            "capture_seconds_bcd": "0x22", "compared_current_tens": "0x20",
            "call_pc": "0x06036bcc", "return_pc": "0x06036bd0",
            "state_sha256": "6b462ba71d416d11837919815739d53f14a1fc2704f9b14def723760ba0b52ea",
            "limits": "The rejected guard branch was observed; per-read elapsed time was not recorded by run08."},
    }
    (HERE / "source_provenance.json").write_text(json.dumps(provenance, indent=2) + "\n")
    result = {
        "schema": 1, "host_contract": host, "sh2_compile_succeeded": True,
        "sh2_code_and_literals_bytes": text_bytes, "sh2_bss_bytes": bss_bytes,
        "trace_only_begin_and_identity_bytes_before_final_link": trace_bytes,
        "sections": sections, "undefined_external_symbols": undefined,
        "stack_usage_compiler_report": (build / "twc_rtc_guard.su").read_text().splitlines(),
        "host_compile_command": host_command, "sh2_compile_command": command,
        "source_sha256": sha((HERE / "twc_rtc_guard.c").read_bytes()),
        "header_sha256": sha((HERE / "twc_rtc_guard.h").read_bytes()),
        "test_sha256": sha((HERE / "test_rtc_guard.c").read_bytes()), "object_sha256": sha(obj),
        "implementation_scope": "Entry-gated pause policy for one identified RTC observation across successful synchronous CD loading.",
        "cookie_layout": {"previous_bcd": "bits0..7", "entry_bcd": "bits8..15", "eligible": "bit16"},
        "mutation": "Only the saved R13 word at0x060c4be8, after success and revalidation.",
        "identity_scope": "Audited TCB/frame identity fields and unchanged saved R13; not every saved frame word.",
        "independent_review": {"reviewer": "prior_art", "result": "No concrete ABI, bounds or valid-BCD predicate blocker for the declared synchronous non-reentrant profile.",
                               "limitation": "No elapsed-time or RTC direction validation; a valid clock change within I/O can be rebased."},
        "actual_saturn_or_sh2_execution_of_component_performed": False,
        "game_or_disc_modified_by_this_verifier": False,
        "limits": ["Final linked growth includes caller and instrumentation changes, not measured here.",
                   "No persistent state, but the caller retains one4-byte cookie on its existing stack.",
                   "Do not activate end() in a trace-only build.",
                   "Reentrant or asynchronous readers invalidate this contract.",
                   "No byte-for-byte identity claim is made for untested saved R8-R12."]}
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({"host_contract": host, "sh2_code_and_literals_bytes": text_bytes,
                      "sh2_bss_bytes": bss_bytes, "trace_only_bytes": trace_bytes,
                      "undefined_external_symbols": undefined, "output": str(args.output)}))


if __name__ == "__main__":
    main()
