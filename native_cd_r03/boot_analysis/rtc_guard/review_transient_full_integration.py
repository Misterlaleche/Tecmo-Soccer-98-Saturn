#!/usr/bin/env python3
"""Independent read-only review of the frozen transient-boot/full688 disc."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import struct

from review_boot_transfer import Elf, ROOT
from check_input_phase_integration import iso_files, CANDIDATE, EPR_SHA

DISC_SHA = "65a49777bb5012ba475318fac1f314c86d289f8469f52a9a380d7af95f5344cf"
ISO_SHA = "7350bc4d965dab6251c7a93b4f7eaeb51da2d496eb4b5710e676318d2492b236"
KERNEL_SHA = "37156de7313be88cc4c46a7cd00377aa17152ff4a026bb27f503efae3431bf41"
TRANSFER_SHA = "ae36fed6a2103eb7af84fc687d724e2423a4ab8d80b03da7753b33ef6d338072"


def sha(data): return hashlib.sha256(data).hexdigest()


def fnv(data):
    value = 0x811c9dc5
    for b in data: value = ((value ^ b)*0x01000193) & 0xffffffff
    return value


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--project", type=Path, default=ROOT/"native_cd_r03/original_boot")
    p.add_argument("--baseline", type=Path, default=Path("/tmp/tecmo_port_artifacts/input_order_frozen"))
    p.add_argument("--iso", type=Path)
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    boot = a.project
    iso_path = a.iso or boot/"game.iso"
    raw, iso = (boot/"game.bin").read_bytes(), iso_path.read_bytes()
    kernel, transfer = (boot/"build/kernel.bin").read_bytes(), (boot/"build/transition.bin").read_bytes()
    program = (boot/"cd/PROGRAM.BIN").read_bytes()
    epr = (ROOT/"intake_r02/recovered/epr20819.24").read_bytes()
    elf, loader = Elf(boot/"build/kernel.elf"), Elf(boot/"game.elf")
    proto_dir = boot/"prototypes/boot_transfer"
    proto = Elf(proto_dir/"full_timing_build/combined.elf")
    m = json.loads((boot/"payload_manifest.json").read_text())
    old = json.loads((a.baseline/"payload_manifest.json").read_text())
    build = json.loads((boot/"build_report.json").read_text())
    files = iso_files(iso)
    checks = []
    def check(name, ok): checks.append({"name": name, "passed": bool(ok)})
    check("exact frozen BIN/ISO identities", sha(raw) == DISC_SHA and sha(iso) == ISO_SHA)
    check("actual raw Mode1 payloads equal the complete ISO",
          len(raw)%2352 == len(iso)%2048 == 0 and len(raw)//2352 == len(iso)//2048
          and all(raw[i:i+12] == b"\0"+b"\xff"*10+b"\0" and raw[i+15] == 1
                  and raw[i+16:i+2064] == iso[(i//2352)*2048:(i//2352+1)*2048]
                  for i in range(0,len(raw),2352)))
    check("verified original EPR", sha(epr) == EPR_SHA == m["source_epr_sha256"])
    check("kernel and transfer match the reviewed combined prototype exactly",
          sha(kernel) == KERNEL_SHA == sha((proto_dir/"full_timing_build/kernel.bin").read_bytes())
          and sha(transfer) == TRANSFER_SHA == sha((proto_dir/"full_timing_build/transfer.bin").read_bytes()))
    check("production allocated sections match the prototype",
          all(elf.section(n) == proto.section(n) and elf.sections[n]["address"] == proto.sections[n]["address"]
              for n in (".transfer", ".text"))
          and elf.sections[".bss"]["address"] == proto.sections[".bss"]["address"]
          and elf.sections[".bss"]["size"] == proto.sections[".bss"]["size"])
    check("ELF exports correspond exactly to both binary payloads",
          elf.section(".transfer") == transfer and elf.section(".text") == kernel
          and {r["name"] for r in elf.rows if r["flags"]&2 and r["size"]} == {".transfer", ".text", ".bss"})
    check("all actual disc payload copies match the reviewed files",
          all(files[n] == data == (boot/"cd"/n).read_bytes()
              for n,data in (("KERNEL.BIN",kernel),("TRANSFER.BIN",transfer),("PROGRAM.BIN",program))))
    check("resident and private-window boundaries are unchanged",
          elf.entry == 0x06000d00 and elf.symbols["_kernel_end"]["address"] == 0x06003c60
          and elf.symbols["_twc_stv_window"]["address"] == 0x06003d00)
    check("full transfer starts with the unchanged transition and complete452-byte body",
          len(transfer) == 536 and transfer[:84] == (a.baseline/"build/transition.bin").read_bytes()
          and elf.symbols["_twc_kernel_boot"]["address"] == 0x002ff054
          and elf.symbols["_twc_kernel_boot"]["bytes"] == 452)
    check("manifest flags describe full timing and transient boot with reportv4",
          all(m[x] is True and build[x] is True for x in ("timing_full_enabled","transient_boot_enabled","start_edge_latch_enabled","input_before_intback_enabled"))
          and not m["timing_begin_enabled"] and not build["timing_begin_enabled"]
          and m["report_version"] == 4 and m["report_bytes"] == 208)
    check("manifest payload identities and checksums are exact",
          m["kernel_sha256"] == sha(kernel) and m["transition_sha256"] == sha(transfer)
          and m["program_sha256"] == sha(program)
          and int(m["kernel_fnv1a32"],16) == fnv(kernel)
          and int(m["transition_fnv1a32"],16) == fnv(transfer))
    defines = {k:int(v,0) for k,v in re.findall(r"#define\s+(TWC_\w+)\s+(0x[0-9a-fA-F]+|[0-9]+)u",(boot/"payload_generated.h").read_text())}
    check("generated loader header matches actual payload counts and FNV",
          all(defines[f"TWC_{n}_BYTES"] == len(data) and defines[f"TWC_{n}_FNV"] == fnv(data)
              for n,data in (("PROGRAM",program),("KERNEL",kernel),("TRANSITION",transfer)))
          and defines["TWC_KERNEL_END"] == 0x06003c60)

    # Inspect the compiled loader call arguments, not only the generated header.
    # These exact PCs belong to this pinned BIN and reviewed compiler output.
    def literal(pc):
        op = struct.unpack(">H",loader.read(pc,2))[0]
        if op >> 12 == 13: return struct.unpack(">I",loader.read(((pc+4)&~3)+4*(op&255),4))[0]
        if op >> 12 == 9: return struct.unpack(">h",loader.read(pc+4+2*(op&255),2))[0] & 0xffffffff
        raise ValueError("Expected SH2 PC-relative constant load")
    def cstring(ptr):
        out = bytearray()
        for i in range(16):
            b = loader.read(ptr+i,1)
            if b == b"\0": return out.decode("ascii")
            out.extend(b)
        raise ValueError("Unterminated loader filename")
    compiled = []
    for call, name_pc, dest_pc, len_pc, hash_pc, expected_dest in (
        (0x0600a09e,0x0600a09c,0x0600a09a,0x0600a096,0x0600a098,0x00280000),
        (0x0600a11e,0x0600a11c,0x0600a116,0x0600a11a,0x0600a118,0x00200000),
        (0x0600a13e,0x0600a13c,0x0600a13a,0x0600a138,0x0600a134,0x002ff000)):
        name = cstring(literal(name_pc))
        entry = {"name":name,"call":call,"destination":literal(dest_pc),"bytes":literal(len_pc),"fnv":literal(hash_pc)}
        compiled.append(entry)
        check(f"compiled loader expects the exact {name} payload",
              loader.read(call,2) == b"\x48\x0b" and entry["destination"] == expected_dest
              and entry["bytes"] == len(files[name]) and entry["fnv"] == fnv(files[name]))
    check("compiled loader calls the checked loader function and source remains unchanged",
          literal(0x0600a090) == loader.symbols["_load_exact"]["address"]
          and loader.read(0x0600a120,2).hex() == "65a3"
          and (boot/"main.c").read_bytes() == (a.baseline/"main.c").read_bytes()
          and "main.o: payload_generated.h" in (boot/"makefile").read_text())

    old_inventory = [(q["kind"],q["raw_offset"],q["bytes"]) for q in old["patches"]]
    new_inventory = [(q["kind"],q["raw_offset"],q["bytes"]) for q in m["patches"]]
    check("same62 original patch extents; no action-button extension introduced", len(new_inventory) == 62 and new_inventory == old_inventory)
    restored = bytearray(program)
    targets_ok = True
    for q in m["patches"]:
        at,n = q["payload_offset"],q["bytes"]
        before = bytes.fromhex(q["original_hex"]) if "original_hex" in q else struct.pack(">I",q["original_be32"])
        after = bytes.fromhex(q["replacement_hex"]) if "replacement_hex" in q else struct.pack(">I",q["replacement_be32"])
        if program[at:at+n] != after or epr[q["raw_offset"]:q["raw_offset"]+n] != before:
            raise ValueError("Patch record does not describe exact original/replacement bytes")
        restored[at:at+n] = before
        if "target_symbol" in q:
            target = elf.symbols[q["target_symbol"]]["address"]+q.get("target_symbol_offset",0)
            targets_ok &= int.from_bytes(after[-4:],"big") == target
    check("every documented patch targets the new ELF and leaves the rest original",
          targets_ok and restored == epr[0x4000:0xfc000])
    check("reviewed input-order block remains unchanged", program[0x5a748:0x5a784] == CANDIDATE)
    check("234 original resource payloads are unchanged from the proven image",
          m["resources"] == old["resources"] and len(m["resources"]) == 234
          and all(sha(files[q["name"]]) == q["sha256"] for q in m["resources"]))
    check("full timing scope and state identities are explicit",
          m["timing_full_supported_commands"] == [0,1,16,17,32,33]
          and m["timing_full_target_address"] == elf.symbols["_full_timing_service"]["address"]
          and m["timing_full_clock_address"] == elf.symbols["_twc_native_frame_state"]["address"]+36
          and m["timing_full_backup_error_address"] == elf.symbols["_twc_native_backup_state"]["address"]+548
          and not m["timing_record_start_enabled"] and "_twc_backup_record_start" not in elf.symbols
          and "_twc_timing_begin" not in elf.symbols and "_twc_trap_688" in elf.symbols)
    check("START pending alias keeps its original v4 format and location contract",
          elf.symbols["_twc_pending_start_edges"]["address"] == elf.symbols["_twc_kernel_report"]["address"]+68
          and all(q["pending_valid_mask"] == 0x30 and q["game_start_mask"] == 0x08000800
                  for q in m["patches"] if q["kind"] == "start_edge_snapshot_tail"))
    regression = proto_dir/"legacy_regression_build"
    check("former timing-begin profile rebuild is byte-identical",
          (regression/"begin_legacy.bin").read_bytes() == (a.baseline/"build/kernel.bin").read_bytes()
          and (regression/"transition.bin").read_bytes() == (a.baseline/"build/transition.bin").read_bytes())
    check("former default profile rebuild is byte-identical",
          (regression/"default_before.bin").read_bytes() == (regression/"default_after.bin").read_bytes())
    wrapper = json.loads((Path(__file__).parent/"timing_full_wrapper_integrated_review.json").read_text())
    check("independent128-case wrapper ABI result is for this exact ELF",
          wrapper["passed"] and wrapper["cases"] == 128 and wrapper["elf_sha256"] == sha(elf.data))
    check("build has no compiler/linker diagnostics", not build["diagnostics"])
    result = {"schema":1,"passed":all(x["passed"] for x in checks),"checks":checks,
              "disc_sha256":sha(raw),"iso_sha256":sha(iso),"iso_path":str(iso_path),
              "kernel_sha256":sha(kernel),"transfer_sha256":sha(transfer),"program_sha256":sha(program),
              "kernel_elf_sha256":sha(elf.data),"manifest_sha256":sha((boot/"payload_manifest.json").read_bytes()),
              "compiled_loader_arguments":compiled,"resident_end":"0x06003c60","free_resident_bytes":160,
              "source_review":{
                  "build":"--transient-boot selects the single combined linker and separate .text/.data and .transfer exports; legacy mode retains its previous link/export flow.",
                  "profile":"--timing-full and --timing-begin are mutually exclusive and both require native backup. Full service is bound at private688; unsupported commands or slots tail-trap with original R4/PR.",
                  "preparer":"verify_boot_layout rejects incomplete transfer bodies, wrong entry stubs, missing/mixed exports, out-of-bounds sections and unexpected resident literals into the temporary page.",
                  "compatibility":"The legacy timing-begin kernel/84-byte transfer and the default profile outputs remain byte-identical; the new profile keeps reportv4 and START-only retention."},
              "limits":["Read-only review; no emulator or image mutation was performed.",
                        "Runtime validation belongs to a fresh run of this exact BIN, not an older saved state.",
                        "The timing arithmetic is separately source-audited; this review checks integration and the actual wrapper ABI."],
              "verifier_sha256":sha(Path(__file__).read_bytes())}
    a.output.write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps({"passed":result["passed"],"checks":len(checks),
                      "failed":[x["name"] for x in checks if not x["passed"]],"output":str(a.output)}))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
