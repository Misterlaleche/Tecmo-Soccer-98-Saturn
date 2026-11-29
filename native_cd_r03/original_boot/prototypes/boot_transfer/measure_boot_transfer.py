#!/usr/bin/env python3
"""Measure a split boot image; do not change production payloads or run it."""
from pathlib import Path
import hashlib
import importlib.util
import json
import struct
import subprocess

HERE = Path(__file__).resolve().parent
BOOT = HERE.parents[1]


def sha(data):
    return hashlib.sha256(data).hexdigest()


def sections(path):
    data = path.read_bytes()
    assert data[:7] == b"\x7fELF\x01\x02\x01"
    h = struct.unpack_from(">16sHHIIIIIHHHHHH", data)
    rows = [struct.unpack_from(">10I", data, h[6] + i * h[11]) for i in range(h[12])]
    s = rows[h[13]]; names = data[s[4]:s[4] + s[5]]
    return data, {names[r[0]:].split(b"\0", 1)[0].decode(): r for r in rows}


def section_data(path, name):
    data, rows = sections(path); row = rows[name]
    return data[row[4]:row[4] + row[5]]


def main():
    build = HERE / "build"; build.mkdir(exist_ok=True)
    source = json.loads((BOOT / "build_report.json").read_text())
    manifest = json.loads((BOOT / "payload_manifest.json").read_text())
    frozen = {name: sha((BOOT / name).read_bytes()) for name in
              ["game.bin", "build/kernel.bin", "build/transition.bin", "payload_manifest.json"]}
    kernel_source = (BOOT / "kernel.c").read_text()
    assert kernel_source.count('section(".text.entry")') == 1
    copied_source = kernel_source.replace('section(".text.entry")', 'section(".text.boot")')
    (build / "kernel_boot_copy.c").write_text(copied_source)
    transition = (BOOT / "transition.s").read_text()
    assert transition.count(".section .text\n") == 1
    (build / "transition_copy.s").write_text(transition.replace(".section .text\n", ".section .text.transfer\n"))
    compile_cmd = next(c for c in source["commands"] if "-c" in c and str(BOOT / "kernel.c") in c)
    cc = compile_cmd[0]
    command = [str(build / "kernel_boot_copy.c") if a == str(BOOT / "kernel.c") else
               str(build / "kernel.o") if a == str(BOOT / "build/kernel.o") else a for a in compile_cmd]
    command[command.index("-c"):command.index("-c")] = ["-I" + str(BOOT), "-fstack-usage"]
    commands = []

    def run(cmd):
        commands.append(cmd)
        result = subprocess.run(cmd, cwd=HERE, capture_output=True, text=True)
        if result.returncode:
            raise RuntimeError(result.stdout + result.stderr)
        if "warning:" in result.stderr.lower():
            raise RuntimeError(result.stderr)
        return result.stdout

    run(command)
    run([cc, "-m2", "-mb", "-c", str(build / "transition_copy.s"), "-o", str(build / "transition.o")])
    run([cc, "-m2", "-mb", "-c", str(HERE / "entry_stub.s"), "-o", str(build / "entry_stub.o")])
    link = next(c for c in source["commands"] if "-nostdlib" in c and c[-1] == str(BOOT / "build/kernel.elf"))
    replacement = {str(BOOT / "build/kernel.o"): str(build / "kernel.o"),
                   str(BOOT / "build/kernel.elf"): str(build / "combined.elf"),
                   "-Wl,-T," + str(BOOT / "kernel.ld"): "-Wl,-T," + str(HERE / "split_kernel.ld"),
                   "-Wl,-Map," + str(BOOT / "build/kernel.map"): "-Wl,-Map," + str(build / "combined.map")}
    link = [replacement.get(a, a) for a in link]
    link[link.index("-o"):link.index("-o")] = [str(build / "transition.o"), str(build / "entry_stub.o")]
    run(link)
    objcopy = next(c[0] for c in source["commands"] if "-O" in c and "binary" in c)
    run([objcopy, "-O", "binary", "--only-section=.text", "--only-section=.data",
         str(build / "combined.elf"), str(build / "kernel.bin")])
    run([objcopy, "-O", "binary", "--only-section=.transfer",
         str(build / "combined.elf"), str(build / "transfer.bin")])
    spec = importlib.util.spec_from_file_location("prepare", BOOT / "prepare_payload.py")
    prepare = importlib.util.module_from_spec(spec); spec.loader.exec_module(prepare)
    symbols = prepare.elf_symbols(build / "combined.elf")
    kernel = (build / "kernel.bin").read_bytes()
    transfer = (build / "transfer.bin").read_bytes()
    old_transfer = (BOOT / "build/transition.bin").read_bytes()
    old_body = section_data(BOOT / "build/kernel.o", ".text.entry")
    new_body = section_data(build / "kernel.o", ".text.boot")
    entry = symbols["_twc_kernel_entry"]["address"]
    body = symbols["_twc_kernel_boot"]["address"]
    end = symbols["_kernel_end"]["address"]
    # A scan is not a general proof against dynamically constructed targets;
    # the relocation audit accompanying this measurement covers code pointers.
    low_code_words = []
    for p in range(0, len(kernel) - 3, 2):
        value = struct.unpack_from(">I", kernel, p)[0]
        if 0x002ff000 <= value < 0x00300000:
            low_code_words.append({"resident_address": hex(0x06000d00 + p), "value": hex(value)})
    checks = {
        "boot_source_only_section_attribute_changed": copied_source.replace('section(".text.boot")', 'section(".text.entry")') == kernel_source,
        "prelink_boot_instructions_and_pool_bytes_identical": old_body == new_body,
        "transition_84bytes_identical": len(old_transfer) == 84 and transfer[:84] == old_transfer,
        "resident_entry_unchanged": entry == 0x06000d00,
        "entry_stub_exact": kernel[:8].hex() == "d001402b00090009" and struct.unpack_from(">I", kernel, 8)[0] == body,
        "entry_stub_bytes12": symbols["_twc_kernel_entry"]["bytes"] == 12,
        "boot_body_after_transition": body == 0x002ff054 and symbols["_twc_kernel_boot"]["bytes"] == 452,
        "transfer_fits_reserved_page": len(transfer) <= 4096 and symbols["_transfer_end"]["address"] <= 0x00300000,
        "kernel_boundaries_preserved": end <= 0x06003d00 and symbols["_twc_stv_window"]["address"] == 0x06003d00,
        "kernel_bin_is_only_high_initialized_sections": len(kernel) == symbols["_kernel_binary_end"]["address"] - 0x06000d00,
        "only_resident_low_code_literal_is_entry_stub": low_code_words == [{"resident_address": "0x6000d08", "value": hex(body)}],
        "all_stable_inputs_unchanged": frozen == {n: sha((BOOT / n).read_bytes()) for n in frozen},
    }
    assert all(checks.values()), checks
    stack = {p.name: p.read_text() for p in build.glob("*.su")}
    report = {
        "schema": 1, "passed": True, "checks": checks,
        "resident_entry": hex(entry), "transient_body_entry": hex(body),
        "transient_body_bytes": symbols["_twc_kernel_boot"]["bytes"],
        "resident_initialized_bytes": len(kernel), "transfer_bytes": len(transfer),
        "resident_end": hex(end), "free_resident_bytes": 0x06003d00 - end,
        "resident_bytes_recovered": manifest["kernel_symbols"]["_kernel_end"]["address"] - end,
        "transfer_end": hex(symbols["_transfer_end"]["address"]),
        "bootstrap_stack_top": "0x002fef00", "loader_report_span": ["0x002fe000", "0x002fe100"],
        "bootstrap_stack_gap_before_report_bytes": 0xe00,
        "initial_stack_usage_compiler_reports": stack,
        "low_code_literal_scan": low_code_words,
        "load_order": ["KERNEL.BIN→00280000, checksum, copy→06000d00",
                       "PROGRAM.BIN→00200000..002f8000, checksum",
                       "TRANSFER.BIN→002ff000..transfer_end, checksum",
                       "Quiesce Jo/SMPC/DMA/display; transition installs SP002fef00 and disables/purges cache",
                       "Unchanged transition copies full original program→06004000..060fc000",
                       "Transition JMP06000d00;12-byte stub JMP transient boot body",
                       "Boot body initializes same high-RAM state and JMP06004000; no normal return to temporary body"],
        "normal_runtime_policy": "No installed service pointer or post-entry callback may target the temporary body; it is dead after the final original-entry jump.",
        "kernel_sha256": sha(kernel), "transfer_sha256": sha(transfer),
        "combined_elf_sha256": sha((build / "combined.elf").read_bytes()),
        "frozen_input_hashes": frozen, "commands": commands,
        "image_generated": False, "emulator_execution": False,
        "not_integrated": True,
    }
    (HERE / "measurement.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({k: report[k] for k in ["passed", "resident_entry", "transient_body_entry",
          "resident_initialized_bytes", "transfer_bytes", "resident_end", "free_resident_bytes",
          "resident_bytes_recovered", "transfer_end"]}, indent=2))


if __name__ == "__main__":
    main()
