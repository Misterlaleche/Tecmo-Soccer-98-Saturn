#!/usr/bin/env python3
"""Hash-gated program/asset preparation for the resident original-entry bridge."""
from pathlib import Path
import argparse
import collections
import hashlib
import json
import re
import struct

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EPR_SHA256 = "01fffeb510af9b3d37ff0c702f91f12562096a091a81e8afe1cef30f5dec7f2c"
START, END = 0x4000, 0xFC000
TRAP_SLOT_OFFSETS = [0x10, 0x28, 0x30, 0x34, 0x3c, 0x40, 0x44, 0x60, 0x64, 0x68, 0x6c, 0x74, 0x88]
FUNCTIONS = [
    (0x9614, "_twc_fs_init", "2fe6ee002fd62fc62fb6ec0e"),
    (0x96BC, "_twc_fs_read", "2fe6e301d2222fd62fc6ec00"),
    (0x9764, "_twc_fs_read_protected", "2fe6e301d23a2fd62fc6ec00"),
]
VBLANK_ORDER_START = 0x5e748
VBLANK_ORDER_ORIGINAL = bytes.fromhex(
    "c41320088b13e28442087202612462244118622cc55b212be24431083122"
    "890342108bfdafef0009d064400b0009c6d0400b0009d06a6002400b0009"
)
VBLANK_ORDER_REPLACEMENT = bytes.fromhex(
    "d0776002400b0009c41320088b13e28442087202612462244118622cc55b"
    "212be24431083122890342108bfdafef0009d062400b0009c6d0400b0009"
)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def fnv(data):
    value = 2166136261
    for byte in data:
        value = ((value ^ byte) * 16777619) & 0xFFFFFFFF
    return value


def elf_symbols(path):
    data = path.read_bytes()
    if data[:7] != b"\x7fELF\x01\x02\x01":
        raise ValueError("Expected big-endian ELF32")
    header = struct.unpack_from(">HHIIIIIHHHHHH", data, 16)
    offset, stride, count = header[5], header[10], header[11]
    sections = [struct.unpack_from(">10I", data, offset + i * stride) for i in range(count)]
    result = {}
    for section in sections:
        if section[1] != 2:
            continue
        strings = sections[section[6]]
        names = data[strings[4]:strings[4] + strings[5]]
        for at in range(section[4], section[4] + section[5], section[9]):
            n, value, size, _, _, _ = struct.unpack_from(">IIIBBH", data, at)
            if n:
                label = names[n:names.index(0, n)].decode("ascii")
                result[label] = {"address": value, "bytes": size}
    return result


def verify_target_profile(symbols, overlay_symbols, saroo):
    """A zero-byte ABS marker rejects stale or mixed target ELF artifacts."""
    expected = {"address": int(saroo), "bytes": 0}
    if symbols.get("_twc_target_saroo") != expected:
        raise ValueError("Requested target does not match the linked kernel")
    if overlay_symbols is not None and overlay_symbols.get("_twc_target_saroo") != expected:
        raise ValueError("Requested target does not match the linked console overlay")
    return {"name": "SAROO" if saroo else "CD_MODE",
            "asr0": 0x38803880 if saroo else 0x1ff01ff0,
            "backup_initializer_slot": 0x20000958 if saroo else 0x06000358,
            "backup_device": 0,
            "additional_resident_bss_bytes": 0}


def verify_boot_layout(elf_path, symbols, kernel, transfer, transient,
                       console_resident=None, console_aux=None, console_runtime=None,
                       console_fs_exports=None, console_extra_exports=None):
    """Reject mixed, truncated or sparse exports before creating CD payloads."""
    base, limit, transfer_base = 0x06000d00, 0x06003d00, 0x002ff000
    end = symbols["_kernel_end"]["address"]
    binary_end = symbols["_kernel_binary_end"]["address"]
    if (symbols["_kernel_start"]["address"] != base or
            not base < binary_end <= end <= limit or
            symbols["_twc_stv_window"]["address"] != limit):
        raise ValueError("Resident kernel exceeds its fixed reservation")
    if len(kernel) != binary_end - base:
        raise ValueError("KERNEL byte count does not cover its initialized region")
    transfer_limit = 2048 if console_resident is not None else 4096
    if not 0 < len(transfer) <= transfer_limit:
        raise ValueError("TRANSFER exceeds the reserved low-RAM page")
    # This exact transition is shared by both layouts; only the following
    # one-shot body and the high-RAM entry change in the transient profile.
    if sha(transfer[:84]) != "ed6919a726e5d4b3220df67ba37becab9ad243f20ff392a61547eb579fdf438a":
        raise ValueError("TRANSFER prefix differs from the verified 84-byte transition")
    if ("_twc_kernel_entry" in symbols) != transient:
        raise ValueError("Transient boot flag does not match the linked entry layout")
    if ("_console_state" in symbols) != (console_resident is not None):
        raise ValueError("Console feature flag does not match the linked persistent state")
    if console_resident is not None:
        from console.audit_fs_caves import FS_EXPORTS
        from console.prepare_console import EXTRA_EXPORTS
        if not transient or console_runtime is None:
            raise ValueError("Console runtime requires the complete transient export")
        if console_fs_exports is None or set(console_fs_exports) != {n for n,_,_ in FS_EXPORTS}:
            raise ValueError("Console FS exports are incomplete")
        if console_extra_exports is None or set(console_extra_exports) != {n for n,_,_ in EXTRA_EXPORTS}:
            raise ValueError("Console retired-region exports are incomplete")
        fragment_exports = {**console_fs_exports, **console_extra_exports}
        fs_bounds = {}
        for name, lo, hi in FS_EXPORTS+EXTRA_EXPORTS:
            address = 0x06000000+lo
            if (symbols["_"+name+"_start"]["address"] != address
                    or symbols["_"+name+"_end"]["address"] != 0x06000000+hi
                    or not address <= symbols["_"+name+"_used_end"]["address"] <= 0x06000000+hi
                    or len(fragment_exports[name]) != hi-lo):
                raise ValueError("Console export exceeds its audited region: " + name)
            fs_bounds["."+name] = (address,hi-lo)
        if (console_aux is None or len(console_aux) != 0x102 or
                symbols["_console_aux_start"]["address"] != 0x06008a9e or
                symbols["_console_aux_end"]["address"] != 0x06008ba0 or
                not 0x06008aa0 <= symbols["_console_aux_code_end"]["address"] <= 0x06008b90 or
                console_aux[0xf2:0xfe].hex() != "06003d3c06003d4406004a6c" or
                len(console_resident) != 0x644 or console_resident[:4].hex() != "000b0009" or
                symbols["_console_resident_start"]["address"] != 0x06008e88 or
                symbols["_console_resident_end"]["address"] != 0x060094cc or
                not 0x06008e8c <= symbols["_console_code_end"]["address"] <= 0x06009480 or
                symbols["_console_state"]["address"] != 0x06009480 or
                symbols["_console_state_end"]["address"] != 0x060094c0 or
                any(console_resident[0x5f8:])):
            raise ValueError("Console code/state exceeds its audited credit-renderer reservation")
        mutable_start = symbols["_console_crt_mutable_start"]["address"]
        mutable_end = symbols["_console_crt_mutable_end"]["address"]
        if not (0x06008e8c <= mutable_start < mutable_end <= 0x06009480 and mutable_end-mutable_start == 64):
            raise ValueError("CRT command buffers exceed their explicit64-byte reservation")
        runtime_start = symbols["_console_runtime_start"]["address"]
        runtime_binary_end = symbols["_console_runtime_binary_end"]["address"]
        runtime_bss_start = symbols["_console_runtime_bss_start"]["address"]
        runtime_bss_end = symbols["_console_runtime_bss_end"]["address"]
        if (runtime_start != 0x002f6648 or not runtime_start < runtime_binary_end <= runtime_bss_end <= 0x002f7000
                or runtime_bss_start != runtime_binary_end or runtime_bss_end != symbols["_console_runtime_end"]["address"]
                or runtime_binary_end-runtime_start != len(console_runtime) or len(console_runtime) & 3):
            raise ValueError("Console runtime initialized/BSS reservation differs")
        name_helper = symbols.get("_name_size", {})
        if name_helper != {"address": 0x06006d7c, "bytes": 28}:
            raise ValueError("Native filename helper is outside the audited statistics pool B")
        # With compressed resources these services run from retired-body
        # exports installed by PROGRAM. Raw resources keep them in the kernel.
        compressed = "_twc_lz_unpack" in symbols
        relocated = {
            "_load_table": (0x06009770, 0x06009884),
            "_twc_bridge_init": (0x06009770, 0x06009884),
            "_twc_pad_init": (0x06006cfc, 0x06006d1a),
            "_twc_cd_hw_read_sectors": (0x060096a8, 0x060096bc),
        }
        service_kind = "Relocated service" if compressed else "Resident service"
        occupied = []
        for name, (lo, hi) in relocated.items():
            if not compressed:
                lo, hi = base, binary_end
            symbol = symbols.get(name, {})
            start, size = symbol.get("address", 0), symbol.get("bytes", 0)
            if not (size > 0 and lo <= start < start+size <= hi):
                raise ValueError(service_kind + " outside its installed export: " + name)
            if any(start < end and previous < start+size for previous, end in occupied):
                raise ValueError(service_kind + " bodies overlap: " + name)
            occupied.append((start, start+size))
        backup_base = symbols.get("_native_backup_base_service", {})
        if (backup_base.get("bytes") != 52 or not base <= backup_base.get("address", 0)
                < backup_base.get("address", 0)+52 <= binary_end):
            raise ValueError("Native backup base service is outside the resident kernel")
        if (symbols["_cd_scratch_start"]["address"] != 0x002ff000
                or symbols["_cd_scratch_end"]["address"] != 0x002ff800
                or symbols["_twc_cd_scratch"] != {"address": 0x002ff000, "bytes": 2048}):
            raise ValueError("Console CD scratch reservation differs")
        if not (base <= symbols["_kernel_bss_start"]["address"] <= symbols["_kernel_bss_end"]["address"] <= limit):
            raise ValueError("Kernel BSS clear can reach consumed TRANSFER scratch")
    elif (console_aux is not None or console_runtime is not None
          or console_fs_exports is not None or console_extra_exports is not None):
        raise ValueError("Console auxiliary/runtime region without console feature")

    data = elf_path.read_bytes()
    header = struct.unpack_from(">HHIIIIIHHHHHH", data, 16)
    rows = [struct.unpack_from(">10I", data, header[5] + i * header[10])
            for i in range(header[11])]
    strings = rows[header[12]]
    names = data[strings[4]:strings[4] + strings[5]]
    allowed = {".text", ".data"} | ({".transfer"} if transient else set())
    if console_resident is not None:
        allowed.update((".console",".console_aux",".console_runtime"))
        allowed.update(fs_bounds)
    expected_kernel = bytearray(len(kernel))
    expected_transfer = None
    expected_console = None
    expected_aux = None
    expected_runtime = None
    expected_fs = {}
    noload = []
    allocated = []
    for row in rows:
        if not (row[2] & 2) or row[5] == 0:
            continue
        name = names[row[0]:].split(b"\0", 1)[0].decode("ascii")
        if row[1] == 8:
            if console_resident is not None:
                bounds = {".bss": (symbols["_kernel_bss_start"]["address"], symbols["_kernel_bss_end"]["address"]),
                          ".cd_scratch": (0x002ff000,0x002ff800),
                          ".console_runtime_bss": (runtime_bss_start,runtime_bss_end)}
                if name not in bounds or (row[3],row[3]+row[5]) != bounds[name]:
                    raise ValueError("Unaccounted or misplaced NOLOAD section: " + name)
            noload.append({"section":name,"address":row[3],"bytes":row[5]})
            continue
        if name not in allowed:
            raise ValueError("Unexported initialized ELF section: " + name)
        chunk = data[row[4]:row[4] + row[5]]
        allocated.append({"section": name, "address": row[3], "bytes": row[5]})
        if console_resident is not None and name in fs_bounds:
            if (row[3],row[5]) != fs_bounds[name]:
                raise ValueError("Console export does not exactly cover its linked section: " + name)
            expected_fs[name[1:]] = chunk
        elif name == ".console_runtime":
            if row[3] != runtime_start or row[5] != len(console_runtime):
                raise ValueError("Runtime export does not exactly cover its linked section")
            expected_runtime = chunk
        elif name == ".console_aux":
            if row[3] != 0x06008a9e or row[5] != len(console_aux):
                raise ValueError("Console auxiliary export does not exactly cover its linked section")
            expected_aux = chunk
        elif name == ".console":
            if row[3] != 0x06008e88 or row[5] != len(console_resident):
                raise ValueError("Console export does not exactly cover its linked section")
            expected_console = chunk
        elif name == ".transfer":
            if row[3] != transfer_base or row[5] != len(transfer):
                raise ValueError("TRANSFER does not exactly cover its linked section")
            expected_transfer = chunk
        else:
            offset = row[3] - base
            if offset < 0 or offset + len(chunk) > len(expected_kernel):
                raise ValueError("KERNEL section is outside its declared export")
            expected_kernel[offset:offset + len(chunk)] = chunk
    if kernel != expected_kernel:
        raise ValueError("KERNEL bytes differ from their linked initialized sections")
    if console_resident != expected_console:
        raise ValueError("Console bytes differ from their linked initialized section")
    if console_aux != expected_aux:
        raise ValueError("Console auxiliary bytes differ from their linked initialized section")
    if console_runtime != expected_runtime:
        raise ValueError("Console runtime bytes differ from their linked initialized section")
    if console_resident is not None and fragment_exports != expected_fs:
        raise ValueError("Console region bytes differ from their linked initialized sections")
    if console_resident is not None and not any(r["section"] == ".cd_scratch" for r in noload):
        raise ValueError("Console CD scratch must be NOLOAD, not initialized transfer bytes")
    body = symbols["_twc_kernel_boot"]
    if transient:
        entry = symbols["_twc_kernel_entry"]
        if (entry["address"] != base or entry["bytes"] != 12 or header[3] != base or
                kernel[:8].hex() != "d001402b00090009" or
                struct.unpack_from(">I", kernel, 8)[0] != body["address"]):
            raise ValueError("Transient resident entry stub differs from its jump contract")
        if (symbols["twc_transition_entry"]["address"] != transfer_base or
                symbols["_transfer_start"]["address"] != transfer_base or
                symbols["_transfer_end"]["address"] != transfer_base + len(transfer) or
                expected_transfer != transfer):
            raise ValueError("TRANSFER bytes do not cover the complete combined ELF export")
        if (body["address"] != transfer_base + 84 or body["bytes"] == 0 or
                symbols["_boot_body_start"]["address"] != body["address"] or
                symbols["_boot_body_end"]["address"] != body["address"] + body["bytes"] or
                body["address"] + body["bytes"] != transfer_base + len(transfer)):
            raise ValueError("Temporary boot body is incomplete or outside its transfer range")
        low_references = [(base + offset, struct.unpack_from(">I", kernel, offset)[0])
                          for offset in range(0, len(kernel) - 3, 2)
                          if transfer_base <= struct.unpack_from(">I", kernel, offset)[0] < 0x00300000]
        if console_resident is not None:
            # Data pointers into the consumed scratch are valid after takeover.
            # The boot entry itself may only occur in the canonical trampoline.
            boot_refs = [r for r in low_references if r[1] == body["address"]]
            reader = symbols["_twc_cd_read_at"]
            # read_at compares its scratch cursor with the one-past end. That
            # literal does not grant ownership of the original palette buffer.
            bad = [r for r in low_references if not (transfer_base <= r[1] < 0x002ff800
                   or (r[1] == 0x002ff800 and reader["address"] <= r[0] < reader["address"]+reader["bytes"]))]
            if boot_refs != [(base+8,body["address"])] or bad:
                raise ValueError("Unexpected resident reference into temporary boot/palette memory")
            persistent_blobs = [("runtime",runtime_start,console_runtime),
                                         ("console",0x06008e88,console_resident),
                                         ("auxiliary",0x06008a9e,console_aux)]
            persistent_blobs += [(name,fs_bounds["."+name][0],blob)
                                 for name,blob in fragment_exports.items()]
            for label, address, blob in persistent_blobs:
                if any(struct.unpack_from(">I",blob,at)[0] == body["address"]
                       for at in range(0,len(blob)-3,2)):
                    raise ValueError("Persistent " + label + " references the consumed boot entry")
        elif low_references != [(base + 8, body["address"])]:
            raise ValueError("Unexpected resident literal into the temporary code page")
    else:
        if body["address"] != base or header[3] != base or len(transfer) != 84:
            raise ValueError("Legacy boot requires its resident body and 84-byte TRANSFER")
    return {"layout": "transient_body" if transient else "resident_body",
            "single_combined_elf": transient, "resident_entry": base,
            "resident_entry_bytes": 12 if transient else body["bytes"],
            "boot_body_entry": body["address"], "boot_body_bytes": body["bytes"],
            "transfer_entry": transfer_base, "transfer_bytes": len(transfer),
            "transfer_end": transfer_base + len(transfer),
            "unchanged_transition_prefix_bytes": 84, "allocated_exports": allocated,
            "noload_sections": noload,
            "console_runtime_export_bytes": len(console_runtime) if console_runtime is not None else 0,
            "cd_scratch_reuses_transfer_after_handoff": console_runtime is not None,
            "runtime_must_not_call_transient_body": transient}


def trap_target(symbols, slot):
    """Resolve a named GC stub or an explicitly supported legacy table slot."""
    name = f"_twc_trap_{0x600 + slot:03x}"
    if name in symbols:
        if symbols[name]["bytes"] != 8:
            raise ValueError("Named trap stub is not exactly eight bytes")
        return symbols[name]["address"], name, 0
    if "_twc_service_stubs" not in symbols or slot not in TRAP_SLOT_OFFSETS:
        raise ValueError("Requested trap slot is not retained in this kernel")
    offset = TRAP_SLOT_OFFSETS.index(slot) * 8
    address = symbols["_twc_service_stubs"]["address"] + offset
    if address + 8 > symbols["_twc_service_stubs_end"]["address"]:
        raise ValueError("Requested trap slot exceeds the legacy table")
    return address, "_twc_service_stubs", offset


def trap_inventory(symbols, kernel):
    """Verify slot identity, saved R0, delay slot and exact linked BRA target."""
    if "_twc_trap_630" in symbols:
        layout = "named_gc"
        retained = sorted(int(name.rsplit("_", 1)[1], 16) - 0x600
                          for name in symbols if name.startswith("_twc_trap_"))
        if not {0x30, 0x88} <= set(retained) <= set(TRAP_SLOT_OFFSETS):
            raise ValueError("Unexpected named trap inventory")
        reporter = symbols["_twc_service_trap"]["address"]
    else:
        layout = "legacy_indexed_13"
        retained = TRAP_SLOT_OFFSETS
        reporter = symbols["_twc_service_stubs_end"]["address"]
        if reporter - symbols["_twc_service_stubs"]["address"] != 8 * len(retained):
            raise ValueError("Unexpected legacy trap table size")
    records = []
    for slot in retained:
        address, name, offset = trap_target(symbols, slot)
        at = address - 0x06000d00
        if address & 3 or at < 0 or at + 8 > len(kernel):
            raise ValueError("Trap address is misaligned or outside the kernel image")
        push, index, branch, delay = struct.unpack_from(">4H", kernel, at)
        displacement = branch & 0xfff
        if displacement & 0x800:
            displacement -= 0x1000
        target = address + 8 + displacement * 2
        if (push != 0x2f06 or index != 0xe000 | (slot >> 2)
                or branch >> 12 != 0xa or delay != 9 or target != reporter):
            raise ValueError("Trap stub register/slot/branch contract failed")
        records.append(dict(slot_offset=slot, original_slot=0x06000600 + slot,
                            symbol=name, symbol_offset=offset, address=address,
                            bytes=8, branch_target=target,
                            encoded_hex=kernel[at:at + 8].hex()))
    return layout, records


def verify_edge_profile(symbols, kernel, start_enabled, actions_enabled):
    """Distinguish the linked producer, without allocating a profile word."""
    if actions_enabled and not start_enabled:
        raise ValueError("Action edge retention requires the START edge profile")
    marker = symbols.get("_twc_action_edges_profile")
    if bool(marker) != actions_enabled:
        raise ValueError("Action edge flag does not match the linked producer profile")
    if not start_enabled:
        return None
    producer = symbols["_twc_start_edges_latch"]
    consumer = symbols["_twc_start_edges_consume"]
    mask = 0x0f000f00 if actions_enabled else 0x08000800
    if actions_enabled:
        if marker != producer:
            raise ValueError("Action profile marker is not the producer alias")
        def body(item):
            offset = item["address"] - 0x06000d00
            if offset < 0 or offset + item["bytes"] > len(kernel):
                raise ValueError("Edge helper is outside the initialized resident")
            return kernel[offset:offset + item["bytes"]]
        if struct.pack(">I", mask) not in body(consumer):
            raise ValueError("Action consumer does not contain its declared game mask")
        if struct.pack(">I", 0x06077f6c) not in body(consumer):
            raise ValueError("Action consumer does not reference the original game snapshot")
        if not all(struct.pack(">I", address) in body(producer)
                   for address in (0x06003e0c, 0x06003e14)):
            raise ValueError("Action producer does not reference the private player presses")
    return {"name": "actions" if actions_enabled else "start",
            "report_version": 5 if actions_enabled else 4,
            "pending_mask": mask if actions_enabled else 0x30,
            "game_mask": mask, "pending_report_offset": 68,
            "producer": producer, "consumer": consumer,
            "marker": marker,
            "private_press_addresses": [0x06003e0c, 0x06003e14] if actions_enabled else [0x06003e2c],
            "policy": "next original snapshot; equal edges coalesce; no ordering or scene expiry"}


def prepare(epr, symbols, game_adapters=False, native_input=False, rtc_guard_trace=False,
            start_edge_latch=False, input_before_intback=False, action_edge_latch=False,
            console_resident=None, console_aux=None, console_runtime=None,
            console_fs_exports=None, console_extra_exports=None, console_demo_loop=False):
    if action_edge_latch and not start_edge_latch:
        raise ValueError("Action edge retention requires the START edge profile")
    if len(epr) != 1048576 or sha(epr) != EPR_SHA256:
        raise ValueError("Refusing an unverified or variant program chip")
    refs = collections.defaultdict(list)
    for at in range(START, END, 2):
        opcode = struct.unpack_from(">H", epr, at)[0]
        if opcode >> 12 != 13:  # MOV.L @(disp,PC),Rn
            continue
        literal = ((at + 4) & ~3) + (opcode & 255) * 4
        if not START <= literal <= END - 4:
            continue
        value = struct.unpack_from(">I", epr, literal)[0]
        physical = value & 0x1FFFFFFF
        if 0x06000610 <= physical <= 0x060006FF or physical in (0x06000728, 0x06000798):
            refs[(literal, value)].append({"raw_instruction_offset": at,
                "runtime_pc": at + 0x06000000, "opcode": f"{opcode:04x}",
                "destination_register": (opcode >> 8) & 15,
                "literal_runtime_address": literal + 0x06000000,
                "instruction": "MOV.L @(disp,PC),Rn"})
    # These counts include the upper cloned code in the full initialized copy;
    # the original startup subsequently clears that upper RAM as its own BSS.
    if len(refs) != 50 or sum(map(len, refs.values())) != 67:
        raise ValueError("Unexpected service/data literal reference inventory")
    peer = json.loads((ROOT / "native_cd_r03/asset_tools/stv_services/patch_manifest.json").read_text())
    for patch in peer["patches"]:
        key = (int(patch["epr_offset"], 16), int(patch["expected_be32"], 16))
        if key not in refs:
            raise ValueError("Missing independently audited instruction-referenced patch")
        observed = {x["raw_instruction_offset"] for x in refs[key]}
        if not {int(x, 16) for x in patch["referencing_instruction_offsets"]} <= observed:
            raise ValueError("Instruction cross-reference differs from independent audit")
    result = bytearray(epr[START:END])
    patches = []
    for (at, value), xrefs in sorted(refs.items()):
        replacement = value + 0x3700
        struct.pack_into(">I", result, at - START, replacement)
        patches.append({"kind": "instruction_referenced_pointer_literal", "raw_offset": at,
                        "payload_offset": at - START, "runtime_address": at + 0x06000000,
                        "original_be32": value, "replacement_be32": replacement,
                        "uncached_alias": bool(value & 0x20000000), "xrefs": xrefs})
    for at, symbol, signature in FUNCTIONS:
        before = epr[at:at + 12]
        if before.hex() != signature:
            raise ValueError(f"Original function signature mismatch at {at:x}")
        target = symbols[symbol]["address"]
        if not 0x06000D00 <= target < 0x06003D00:
            raise ValueError("Filesystem bridge target outside resident kernel")
        # Tail jump preserves the original caller's PR and R4/R5/R6 parameters.
        after = bytes.fromhex("d001402b00090009") + struct.pack(">I", target)
        result[at - START:at - START + 12] = after
        patches.append({"kind": "filesystem_entry_tail_jump", "raw_offset": at,
                        "payload_offset": at - START, "runtime_address": at + 0x06000000,
                        "original_hex": before.hex(), "replacement_hex": after.hex(),
                        "target_symbol": symbol, "target_address": target,
                        "abi": "R4 name/R5 destination/R6 ignored for readers; PR preserved"})
    if game_adapters:
        contract = json.loads((HERE / "adapters/adapter_contract.json").read_text())
        if not contract["passed"] or contract["source_epr_sha256"] != sha(epr):
            raise ValueError("Game adapter source contract is not verified for this EPR")
        table_symbols = {"ACCT_TBL": "_twc_load_acct_table", "CAPA_TBL": "_twc_load_capa_table"}
        for table in contract["tables"]:
            at = table["entry"]
            symbol = table_symbols[table["name"]]
            target = symbols[symbol]["address"]
            before = epr[at:at + 12]
            if before.hex() != table["original_first12"] or not 0x06000D00 <= target < 0x06003D00:
                raise ValueError("Table adapter signature or resident target mismatch")
            after = bytes.fromhex("d001402b00090009") + struct.pack(">I", target)
            result[at - START:at - START + 12] = after
            patches.append({"kind": "game_table_entry_tail_jump", "raw_offset": at,
                            "payload_offset": at - START, "runtime_address": at + 0x06000000,
                            "original_hex": before.hex(), "replacement_hex": after.hex(),
                            "target_symbol": symbol, "target_address": target,
                            "table": table["name"], "abi": "No arguments; original caller PR preserved"})
        sound = contract["sound"]
        at = sound["literal_offset"]
        before = struct.unpack_from(">I", epr, at)[0]
        target = symbols[sound["target_symbol"]]["address"]
        if before != sound["expected_literal"] or not 0x06000D00 <= target < 0x06003D00:
            raise ValueError("Sound bridge literal or resident target mismatch")
        struct.pack_into(">I", result, at - START, target)
        patches.append({"kind": "platform_port_bridge_literal", "raw_offset": at,
                        "payload_offset": at - START, "runtime_address": at + 0x06000000,
                        "original_be32": before, "replacement_be32": target,
                        "target_symbol": sound["target_symbol"]})
        for edit in sound["opcode_patches"]:
            at = edit["offset"]
            before, after = bytes.fromhex(edit["expected"]), bytes.fromhex(edit["replacement"])
            if epr[at:at + 2] != before or epr[at + 2:at + 4] != bytes.fromhex("2200"):
                raise ValueError("Sound store or retained shadow delay-slot mismatch")
            result[at - START:at - START + 2] = after
            patches.append({"kind": "sound_store_to_preserving_jsr", "raw_offset": at,
                            "payload_offset": at - START, "runtime_address": at + 0x06000000,
                            "original_hex": before.hex(), "replacement_hex": after.hex(),
                            "retained_delay_slot_hex": "2200", "call_register": "R1"})
        for table in contract["tables"]:
            at, count = table["raw_offset"], table["bytes"]
            if result[at - START:at - START + count] != epr[at:at + count]:
                raise ValueError("Patched PROGRAM.BIN must retain original table spans exactly")
            if sha(epr[at:at + count]) != table["sha256"]:
                raise ValueError("Original table SHA256 differs from adapter contract")
    if native_input:
        at, instruction = 0x629ac, 0x62922
        before = struct.unpack_from(">I", epr, at)[0]
        opcode = struct.unpack_from(">H", epr, instruction)[0]
        shadow = symbols["_twc_jamma_mmio_shadow"]
        target = shadow["address"]
        if before != 0x20400001 or opcode != 0xd822 or ((instruction + 4) & ~3) + (opcode & 255) * 4 != at:
            raise ValueError("Original INTBACK packer pointer/XREF mismatch")
        if shadow["bytes"] != 12 or not 0x06000d00 <= target <= 0x06003cf4:
            raise ValueError("JAMMA shadow must be12 bytes entirely inside the resident kernel")
        struct.pack_into(">I", result, at - START, target)
        if result[instruction - START:instruction - START + 2] != epr[instruction:instruction + 2]:
            raise ValueError("Original INTBACK packer instruction was modified")
        patches.append({"kind": "native_jamma_shadow_literal", "raw_offset": at,
                        "payload_offset": at - START, "runtime_address": at + 0x06000000,
                        "original_be32": before, "replacement_be32": target,
                        "target_symbol": "_twc_jamma_mmio_shadow", "target_bytes": 12,
                        "xrefs": [{"raw_instruction_offset": instruction, "runtime_pc": instruction + 0x06000000,
                                   "opcode": "d822", "destination_register": 8,
                                   "literal_runtime_address": at + 0x06000000,
                                   "instruction": "MOV.L @(disp,PC),R8"}]})
    if rtc_guard_trace:
        at, instruction = 0x36ca8, 0x36b80
        before = struct.unpack_from(">I", epr, at)[0]
        if before != 0x0605a4f0 or epr[instruction:instruction + 2] != bytes.fromhex("d949"):
            raise ValueError("RTC guard submitter literal/XREF differs from audited source")
        if epr[0x36bca:0x36bd4].hex() != "d53a490b6453afdb0009":
            raise ValueError("RTC rejected path no longer matches the audited submission sequence")
        all_xrefs = []
        for pc in range(START, END, 2):
            opcode = struct.unpack_from(">H", epr, pc)[0]
            if opcode >> 12 == 13 and ((pc + 4) & ~3) + (opcode & 255) * 4 == at:
                all_xrefs.append(pc)
        if all_xrefs != [instruction]:
            raise ValueError("RTC submitter cell must have exactly the independently audited MOV.L XREF")
        target, target_symbol, target_offset = trap_target(symbols, 0x30)
        struct.pack_into(">I", result, at - START, target)
        patches.append({"kind": "rtc_rejection_diagnostic_literal", "raw_offset": at,
                        "payload_offset": at - START, "runtime_address": at + 0x06000000,
                        "original_be32": before, "replacement_be32": target,
                        "target_symbol": target_symbol, "target_symbol_offset": target_offset,
                        "diagnostic_alias": "630 identifies this trace trap; it is not an original BIOS630 invocation",
                        "expected_trap_call_pc": 0x06036bcc, "expected_trap_return_pc": 0x06036bd0,
                        "preserved_old_seconds_register": "R13", "current_rtc_seconds_address": 0x0605e162,
                        "unchanged_rejection_instructions_hex": "d53a490b6453afdb0009",
                        "xrefs": [{"raw_instruction_offset": instruction, "runtime_pc": instruction + 0x06000000,
                                   "opcode": "d949", "destination_register": 9,
                                   "literal_runtime_address": at + 0x06000000,
                                   "instruction": "MOV.L @(disp,PC),R9"}]})
    if start_edge_latch:
        if not native_input:
            raise ValueError("START edge retention requires the native input publisher")
        at = 0x44e6
        expected = bytes.fromhex("6bf66cf66df6000b6ef6")
        if epr[at:at + len(expected)] != expected:
            raise ValueError("Original input snapshot epilogue differs from the audited source")
        if epr[0x418e:0x4192].hex() != "b1290009" or epr[0x41c8:0x41cc].hex() != "b10c0009":
            raise ValueError("Original input snapshot caller contracts differ")
        target = symbols["_twc_start_edges_tail"]["address"]
        if target & 1 or symbols["_twc_start_edges_tail"]["bytes"] != 12:
            raise ValueError("START consumer tail has an invalid SH2 entry")
        replacement = bytes.fromhex("d001402b0009") + struct.pack(">I", target)
        result[at - START:at - START + len(expected)] = replacement
        patches.append({"kind": "start_edge_snapshot_tail", "raw_offset": at,
                        "payload_offset": at - START, "runtime_address": at + 0x06000000,
                        "original_hex": expected.hex(), "replacement_hex": replacement.hex(),
                        "target_symbol": "_twc_start_edges_tail", "target_address": target,
                        "literal_runtime_address": 0x060044ec,
                        "snapshot_entry": 0x060043e4,
                        "snapshot_callers": [0x0600418e, 0x060041c8],
                        "replayed_original_pops": [11, 12, 13, 14],
                        "preserved_next_function_entry": 0x060044f0,
                        "pending_report_offset": 68, "pending_valid_mask": 0x0f000f00 if action_edge_latch else 0x30,
                        "game_start_mask": 0x08000800,
                        "action_edge_latch_enabled": action_edge_latch,
                        "game_action_mask": 0x0f000f00 if action_edge_latch else None,
                        "delivery_policy": ("replace only A/B/C/START bits from retained native presses; acknowledge atomically; equal edges coalesce; no ordering or scene expiry"
                                            if action_edge_latch else "replace only START bits from retained native presses; acknowledge atomically")})
    if input_before_intback:
        if not native_input:
            raise ValueError("Input-before-INTBACK requires the native610 service")
        at = VBLANK_ORDER_START
        before, after = VBLANK_ORDER_ORIGINAL, VBLANK_ORDER_REPLACEMENT
        if len(before) != 60 or len(after) != 60 or epr[at:at + 60] != before:
            raise ValueError("Original VBlank call-order signature differs from the audited source")
        if result[at - START:at - START + 60] != before:
            raise ValueError("Another patch already changes the VBlank call-order span")
        if (epr[0x5e904:0x5e908] != bytes.fromhex("0605dd14") or
                result[0x5e928 - START:0x5e92c - START] != bytes.fromhex("06003d10")):
            raise ValueError("VBlank SGL/native610 literal cells differ from the audited bindings")
        # The40-byte condition/FRT block moves+8 with its four branch opcodes
        # intact. Its skip-SGL edge now reaches the callback at5e77e; native610
        # has already run once. Only the two MOV.L displacements need changing.
        if (after[8:48] != before[:40] or after[50:54] != before[42:46] or
                after[54:60] != before[46:52] or after[2:8] != before[54:60]):
            raise ValueError("VBlank reorder does not preserve the audited instruction blocks")
        result[at - START:at - START + 60] = after
        native_pool = next(p for p in patches if p["raw_offset"] == 0x5e928)
        if len(native_pool["xrefs"]) != 1 or native_pool["xrefs"][0]["raw_instruction_offset"] != 0x5e77c:
            raise ValueError("Native610 source literal must have its unique audited VBlank reference")
        native_pool["xref_basis"] = "xrefs describe original source; live_xrefs describe the reordered program"
        native_pool["live_xrefs"] = [dict(native_pool["xrefs"][0],
                                          raw_instruction_offset=0x5e748,
                                          runtime_pc=0x0605e748, opcode="d077")]
        patches.append({"kind": "vblank_native_input_before_intback", "raw_offset": at,
                        "payload_offset": at - START, "runtime_address": at + 0x06000000,
                        "original_hex": before.hex(), "replacement_hex": after.hex(),
                        "original_sha256": sha(before), "replacement_sha256": sha(after),
                        "requires_native_input": True, "resident_growth_bytes": 0,
                        "original_native_call_pc": 0x0605e780,
                        "native_call_pc": 0x0605e74c, "native_return_pc": 0x0605e750,
                        "optional_sgl_call_pc": 0x0605e77a, "optional_sgl_return_pc": 0x0605e77e,
                        "callback_call_pc": 0x0605e780, "callback_return_pc": 0x0605e784,
                        "native_literal_cell": 0x0605e928, "native_private_slot": 0x06003d10,
                        "sgl_literal_cell": 0x0605e904, "sgl_function": 0x0605dd14,
                        "callback_gbr_offset": 0x340,
                        "skip_sgl_branch": {"pc": 0x0605e754, "target": 0x0605e77e, "opcode": "8b13"},
                        "call_order_sgl_enabled": ["native610", "sgl5dd14", "gbr340_callback"],
                        "call_order_sgl_skipped": ["native610", "gbr340_callback"],
                        "shifted_frt_block": {"original_raw_span": [0x5e748, 0x5e770],
                                              "new_raw_span": [0x5e750, 0x5e778],
                                              "counter_address": 0xfffffe12, "threshold": 0x44},
                        "unchanged_epilogue_address": 0x0605e784,
                        "preserved_contract": "One native tick per VBlank on both paths; SF guard, IRQ masking, PIO restore, original INTBACK and outer frame unchanged",
                        "review_scope": "Exact-source call-order adaptation; arbitrary dynamic mid-block targets and physical Saturn timing are not proven"})
    if console_resident is not None:
        from console.prepare_console import patch_console
        result, console_patches = patch_console(result, epr, symbols, console_resident, console_aux,
                                                console_runtime, console_fs_exports, console_extra_exports,
                                                demo_loop=console_demo_loop)
        superseded = [p for p in patches if 0x8a9e <= p["raw_offset"] < 0x8ba0]
        if ([p["raw_offset"] for p in superseded] != [0x8b50,0x8b54,0x8b60,0x8b6c] or
                any(p["kind"] != "instruction_referenced_pointer_literal" for p in superseded)):
            raise ValueError("Former idle-poll service relocations differ from audited inventory")
        patches = [p for p in patches if p not in superseded]
        aux_patch = next(p for p in console_patches if p["kind"] == "console_auxiliary_in_former_idle_poll")
        aux_patch["superseded_original_service_pointer_patches"] = superseded
        patches.extend(console_patches)
    covered = set()
    for patch in patches:
        count = len(bytes.fromhex(patch["replacement_hex"])) if "replacement_hex" in patch else 4
        patch["bytes"] = count
        for i in range(patch["payload_offset"], patch["payload_offset"] + count):
            if i in covered:
                raise ValueError("Patches overlap")
            covered.add(i)
    unexpected = [i for i, (a, b) in enumerate(zip(epr[START:END], result)) if a != b and i not in covered]
    if unexpected:
        raise ValueError("Unexpected mutation outside documented patch extents")
    return bytes(result), patches


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--epr", type=Path, default=ROOT / "intake_r02/recovered/epr20819.24")
    ap.add_argument("--game-adapters", action="store_true")
    ap.add_argument("--native-input", action="store_true")
    ap.add_argument("--rtc-guard-trace", action="store_true")
    ap.add_argument("--rtc-io-rebase", action="store_true")
    ap.add_argument("--compact-diagnostics", action="store_true")
    ap.add_argument("--start-edge-latch", action="store_true")
    ap.add_argument("--action-edge-latch", action="store_true")
    ap.add_argument("--timing-begin", action="store_true")
    ap.add_argument("--timing-full", action="store_true")
    ap.add_argument("--transient-boot", action="store_true")
    ap.add_argument("--input-before-intback", action="store_true")
    ap.add_argument("--console-mode", action="store_true")
    ap.add_argument("--console-kit-cache", action="store_true")
    ap.add_argument("--console-audio-reuse", action="store_true")
    ap.add_argument("--console-demo-loop", action="store_true")
    ap.add_argument("--saroo", action="store_true")
    args = ap.parse_args()
    if args.timing_full and args.timing_begin:
        ap.error("--timing-full and --timing-begin are mutually exclusive")
    if args.action_edge_latch and not args.start_edge_latch:
        ap.error("--action-edge-latch requires --start-edge-latch")
    if args.console_kit_cache and not args.console_mode:
        ap.error("--console-kit-cache requires --console-mode")
    if args.console_audio_reuse and not args.console_kit_cache:
        ap.error("--console-audio-reuse requires --console-kit-cache")
    if args.console_demo_loop and not args.console_mode:
        ap.error("--console-demo-loop requires --console-mode")
    if args.saroo and not args.console_mode:
        ap.error("--saroo requires --console-mode")
    epr = args.epr.read_bytes()
    symbols = elf_symbols(HERE / "build/kernel.elf")
    target_profile = verify_target_profile(symbols,
        elf_symbols(HERE / "build/console_overlay.elf") if args.console_mode else None,
        args.saroo)
    if args.saroo:
        target_profile["contract_sha256"] = sha((HERE / "console/contracts/saroo.json").read_bytes())
    expected_report_bytes = 208 if args.compact_diagnostics else 328
    if symbols["_twc_kernel_report"]["bytes"] != expected_report_bytes:
        raise ValueError("Requested diagnostic profile does not match the linked kernel report")
    if ("_twc_stv_call_counts" in symbols) == args.compact_diagnostics:
        raise ValueError("Requested diagnostic profile does not match the linked leaf-call counters")
    if ("_twc_rtc_guard_begin" in symbols) != args.rtc_io_rebase:
        raise ValueError("RTC I/O rebase flag does not match the linked kernel helper")
    if ("_twc_start_edges_latch" in symbols) != args.start_edge_latch:
        raise ValueError("START edge flag does not match the linked kernel producer")
    if ("_twc_timing_begin" in symbols) != args.timing_begin:
        raise ValueError("Timing-begin flag does not match the linked service")
    if ("_full_timing_service" in symbols) != args.timing_full or ("_twc_backup_timing" in symbols) != args.timing_full:
        raise ValueError("Timing-full flag does not match the linked service")
    if args.timing_full:
        if not args.native_input or "_twc_native_backup_state" not in symbols:
            raise ValueError("Timing-full requires native input and backup state")
        if symbols["_twc_native_backup_state"]["bytes"] != 552 or symbols["_twc_native_frame_state"]["bytes"] != 48:
            raise ValueError("Timing-full state sizes differ from the verified contract")
        if "_twc_trap_688" not in symbols or "_twc_backup_record_start" in symbols:
            raise ValueError("Timing-full fallback/accounting scope differs from the requested profile")
    if args.timing_begin:
        if not args.native_input or "_twc_native_backup_state" not in symbols:
            raise ValueError("Timing-begin requires native input and backup state")
        if symbols["_twc_timing_clock"]["address"] != symbols["_twc_native_frame_state"]["address"] + 36:
            raise ValueError("Timing-begin clock alias differs from the canonical counter")
        if symbols["_twc_timing_backup_error"]["address"] != symbols["_twc_native_backup_state"]["address"] + 548:
            raise ValueError("Timing-begin error alias differs from the backup state")
        if "_twc_trap_688" not in symbols:
            raise ValueError("Timing-begin must retain its unsupported-command trap")
    if args.start_edge_latch and not (args.native_input and args.compact_diagnostics):
        raise ValueError("START edge retention requires native input and compact diagnostics")
    if args.input_before_intback and not args.native_input:
        raise ValueError("Input-before-INTBACK requires native input")
    if args.console_mode and not all((args.game_adapters, args.native_input, args.rtc_io_rebase,
            args.start_edge_latch, args.action_edge_latch, args.timing_full,
            args.transient_boot, args.input_before_intback)):
        raise ValueError("Console mode requires the complete native production profile")
    if ("_twc_kit_cache_active" in symbols) != args.console_kit_cache:
        raise ValueError("Selector cache flag does not match the linked persistent state")
    if ("_twc_audio_reuse" in symbols) != args.console_audio_reuse:
        raise ValueError("Audio reuse flag does not match the linked helper")
    if ("_twc_demo_stop_then_cleanup" in symbols) != args.console_demo_loop:
        raise ValueError("Demo loop flag does not match its natural-exit stop veneer")
    reuse_helpers = [name for name in ("_twc_motion_reuse", "_twc_audio_reuse") if name in symbols]
    if reuse_helpers:
        for name in [*reuse_helpers, "_twc_kernel_fnv"]:
            entry = symbols[name]
            if not (0x002f6648 <= entry["address"] < entry["address"] + entry["bytes"] <= 0x002f7000):
                raise ValueError("Reuse helper/hash exceeds the installed runtime: " + name)
    if args.console_kit_cache:
        cache_state = symbols["_twc_kit_cache_active"]
        if (cache_state["bytes"] != 4 or not symbols["_kernel_bss_start"]["address"]
                <= cache_state["address"] < cache_state["address"]+4
                <= symbols["_kernel_bss_end"]["address"]):
            raise ValueError("Selector cache state exceeds its four-byte resident BSS reservation")
    console_resident = (HERE / "build/console_resident.bin").read_bytes() if args.console_mode else None
    console_aux = (HERE / "build/console_aux.bin").read_bytes() if args.console_mode else None
    console_runtime = (HERE / "build/console_runtime.bin").read_bytes() if args.console_mode else None
    console_fs_exports = None
    console_extra_exports = None
    if args.console_mode:
        from console.audit_fs_caves import FS_EXPORTS
        from console.prepare_console import EXTRA_EXPORTS
        console_fs_exports = {name: (HERE / ("build/"+name+".bin")).read_bytes() for name,_,_ in FS_EXPORTS}
        console_extra_exports = {name: (HERE / ("build/"+name+".bin")).read_bytes() for name,_,_ in EXTRA_EXPORTS}
    program, patches = prepare(epr, symbols, args.game_adapters, args.native_input,
                               args.rtc_guard_trace, args.start_edge_latch, args.input_before_intback,
                               args.action_edge_latch, console_resident, console_aux, console_runtime,
                               console_fs_exports, console_extra_exports, args.console_demo_loop)
    kernel = (HERE / "build/kernel.bin").read_bytes()
    edge_profile = verify_edge_profile(symbols, kernel, args.start_edge_latch, args.action_edge_latch)
    transfer = (HERE / "build/transition.bin").read_bytes()
    boot_layout = verify_boot_layout(HERE / "build/kernel.elf", symbols, kernel, transfer,
                                     args.transient_boot, console_resident, console_aux, console_runtime,
                                     console_fs_exports, console_extra_exports)
    trap_layout, trap_stubs = trap_inventory(symbols, kernel)
    if args.start_edge_latch:
        if symbols["_twc_pending_start_edges"]["address"] != symbols["_twc_kernel_report"]["address"] + 68:
            raise ValueError("Pending START word is outside its declared report field")
        tail = symbols["_twc_start_edges_tail"]["address"]
        at = tail - 0x06000d00
        words = struct.unpack_from(">6H", kernel, at)
        displacement = words[4] & 0xfff
        if displacement & 0x800:
            displacement -= 0x1000
        if (words[:4] != (0x6bf6, 0x6cf6, 0x6df6, 0x6ef6)
                or words[4] >> 12 != 0xa or words[5] != 9
                or tail + 12 + 2 * displacement != symbols["_twc_start_edges_consume"]["address"]):
            raise ValueError("START tail does not replay the original pops and reach its consumer")
    if symbols["_kernel_end"]["address"] > 0x06003D00 or len(kernel) > 0x3000:
        raise ValueError("Resident kernel exceeds reservation")
    if len(transfer) > (2048 if args.console_mode else 4096):
        raise ValueError("Transition exceeds last low-RAM page")
    cd = HERE / "cd"
    cd.mkdir(exist_ok=True)
    console_overlay = None
    runtime_memory = None
    fs_caves = None
    statistics_cave = None
    auxiliary_caves = None
    selector_cache = None
    audio_reuse = None
    bootstrap_clock = None
    if args.console_mode:
        from console.audit_runtime_memory import audit_runtime_memory
        from console.audit_fs_caves import audit_fs_caves
        from console.audit_statistics_cave import audit_statistics_cave
        from console.audit_aux_caves import audit_aux_caves
        runtime_memory = audit_runtime_memory(epr)
        fs_caves = audit_fs_caves(epr)
        statistics_cave = audit_statistics_cave(epr)
        auxiliary_caves = audit_aux_caves(epr)
        if args.console_kit_cache:
            from console.audit_selector_memory import audit_selector_memory
            selector_cache = audit_selector_memory(epr, ROOT / "native_cd_r03/assets/filesystem")
            selector_cache["report_abi"] = {
                "hit_lba": 0,
                "hit_bytes": 55668,
                "hit_completed_reads": "One logical completed request after verifying the copied bytes with FNV",
                "hit_physical_cd_counters": "Unchanged: no root lookup, sector read or hardware command",
                "policy": "Three FIFO entries; exact selector wait lifetime and exact kit destinations only"}
        if args.console_audio_reuse:
            from console.audit_audio_reuse import audit_audio_reuse
            assets_dir = ROOT / "native_cd_r03/assets/filesystem"
            audio_assets = {p.name:p.read_bytes() for p in assets_dir.glob("SE_*")}
            audio_assets["SG_DRV.DAT"] = (assets_dir / "SG_DRV.DAT").read_bytes()
            audio_reuse = audit_audio_reuse(epr, audio_assets)
            audio_reuse.update(integrated=True, hit_lba=0,
                linked_helper=symbols["_twc_audio_reuse"],
                physical_io="No bank-sector read on a hit; ordinary ISO lookup and original driver/SEQ reads remain",
                scope="Static build proof; actual hit/fallback and timing require emulator or hardware evidence")
        bootstrap_clock = json.loads((HERE / "console/contracts/bootstrap_clock.json").read_text())
        stack = bootstrap_clock["bios_entry_stack"]
        if (bootstrap_clock["source_epr_sha256"] != sha(epr)
                or stack["override_slot"] != 0x060002ac
                or stack["original_stack_literal_raw"] != 0x64e80
                or stack["original_SGL_stack_pointer"] != 0x060ff700
                or struct.unpack_from(">I",epr,0x64e80)[0] != 0x060ff700):
            raise ValueError("Retail slave stack differs from the original SGL contract")
        for row in bootstrap_clock["guards"]:
            data = epr[row["raw_offset"]:row["raw_offset"]+row["bytes"]]
            if data.hex() != row["expected_hex"] or sha(data) != row["sha256"]:
                raise ValueError("Original bootstrap/stack source preimage changed")
        console_overlay = (HERE / "build/console_overlay.bin").read_bytes()
        if (not 16 < len(console_overlay) <= 0x10000 or struct.unpack_from(">4I",console_overlay) !=
                (0x54434f38,1,len(console_overlay),0x00200010)):
            raise ValueError("Console overlay header/extent is invalid")
        (cd / "CONSOLE.BIN").write_bytes(console_overlay)
    elif (cd / "CONSOLE.BIN").exists():
        # This is a generated payload, so historical builds must not inherit it.
        (cd / "CONSOLE.BIN").unlink()
    files = []
    demo_seq_report = None
    catalog_root = ROOT / "native_cd_r03/assets/filesystem"
    catalog = json.loads((catalog_root / "catalog_manifest.json").read_text())
    decoded_root = ROOT / "native_cd_r03/assets"
    decoded = {r["name"]: r for r in json.loads((decoded_root / "export_manifest.json").read_text())["resources"]}
    if len(catalog["files"]) != 234:
        raise ValueError("Unexpected catalog entry count")
    for item in catalog["files"]:
        name = item["name"]
        if not re.fullmatch(r"[A-Z0-9_]{1,8}\.[A-Z0-9_]{1,3}", name):
            raise ValueError(f"Not an ISO8.3 name: {name}")
        raw = (catalog_root / name).read_bytes()
        if len(raw) != item["bytes"] or sha(raw) != item["sha256"]:
            raise ValueError(f"Catalog export mismatch: {name}")
        data, treatment = raw, "unchanged_bounded_catalog_span"
        if name in decoded:
            data = (decoded_root / name).read_bytes()
            if len(data) != decoded[name]["bytes"] or sha(data) != decoded[name]["sha256"]:
                raise ValueError(f"Decoded replacement mismatch: {name}")
            treatment = "verified_protection_decoded_original_resource"
        if args.console_demo_loop and name == "SE_05.SEQ":
            from console.seq_loop import transform_demo_seq
            data, demo_seq_report = transform_demo_seq(data)
            if sha((catalog_root / "SG_DRV.DAT").read_bytes()) != demo_seq_report["required_driver_sha256"]:
                raise ValueError("Demo sequence looping requires the verified original sound driver")
            treatment = "derived_native_demo_sequence_loop"
        (cd / name).write_bytes(data)
        files.append({"name": name, "bytes": len(data), "sha256": sha(data), "treatment": treatment,
                      "original_catalog_sha256": item["sha256"]})
    if sum(f["treatment"].startswith("verified_") for f in files) != 3:
        raise ValueError("Expected exactly three decoded replacements")
    for name, data in [("PROGRAM.BIN", program), ("KERNEL.BIN", kernel), ("TRANSFER.BIN", transfer)]:
        if any(x["name"] == name for x in files):
            raise ValueError("Payload collides with original resource name")
        (cd / name).write_bytes(data)
    for name in ["ABS.TXT", "BIB.TXT", "CPY.TXT"]:
        (cd / name).write_text("TWC98 R03 resident original-entry experiment. Controlled service traps; not a completed game port.\n")
    if len(files) + 7 + int(args.console_mode) > 256:
        raise ValueError("Jo root entry capacity exceeded")
    header = ["/* Generated: exact payload identities and disjoint runtime layout. */"]
    for label, data in [("PROGRAM", program), ("KERNEL", kernel), ("TRANSITION", transfer)]:
        header += [f"#define TWC_{label}_BYTES {len(data)}u", f"#define TWC_{label}_FNV 0x{fnv(data):08x}u"]
    header += [f"#define TWC_KERNEL_END 0x{symbols['_kernel_end']['address']:08x}u", ""]
    (HERE / "payload_generated.h").write_text("\n".join(header))
    report = {"schema": 1, "source_epr_sha256": sha(epr), "full_initialized_raw_span": [START, END],
        "copied_bytes": len(program), "program_sha256": sha(program), "program_fnv1a32": f"{fnv(program):08x}",
        "kernel_sha256": sha(kernel), "kernel_fnv1a32": f"{fnv(kernel):08x}",
        "kernel_image_bytes": len(kernel), "kernel_symbols": symbols,
        "transition_sha256": sha(transfer), "transition_fnv1a32": f"{fnv(transfer):08x}",
        "transition_bytes": len(transfer), "boot_layout": boot_layout, "patches": patches,
        "unique_literal_patches": 46 if args.console_mode else 50, "mov_l_xrefs": 67,
        "source_literal_inventory": 50, "source_mov_l_inventory": 67,
        "function_entry_patches": 3 + (2 if args.game_adapters else 0),
        "game_adapters_enabled": args.game_adapters,
        "native_input_enabled": args.native_input,
        "native_input_extra_patches": 1 if args.native_input else 0,
        "rtc_guard_trace_enabled": args.rtc_guard_trace,
        "rtc_guard_trace_extra_patches": 1 if args.rtc_guard_trace else 0,
        "rtc_io_rebase_enabled": args.rtc_io_rebase,
        "start_edge_latch_enabled": args.start_edge_latch,
        "action_edge_latch_enabled": args.action_edge_latch,
        "edge_profile": edge_profile,
        "timing_begin_enabled": args.timing_begin,
        "timing_full_enabled": args.timing_full,
        "transient_boot_enabled": args.transient_boot,
        "input_before_intback_enabled": args.input_before_intback,
        "console_mode_enabled": args.console_mode,
        "console_kit_cache_enabled": args.console_kit_cache,
        "console_audio_reuse_enabled": args.console_audio_reuse,
        "console_demo_loop_enabled": args.console_demo_loop,
        "saroo_enabled": args.saroo, "target": target_profile["name"],
        "target_profile": target_profile,
        "console": ({"abi": 1, "state_address": 0x06009480, "state_bytes": 64,
                     "resident_bytes": len(console_resident), "resident_sha256": sha(console_resident),
                     "auxiliary_bytes": len(console_aux), "auxiliary_sha256": sha(console_aux),
                     "runtime_bytes": len(console_runtime), "runtime_sha256": sha(console_runtime),
                     "runtime_span": [symbols["_console_runtime_start"]["address"], symbols["_console_runtime_end"]["address"]],
                     "runtime_carrier_raw_span": [0xfa000,0xfa000+len(console_runtime)],
                     "runtime_memory_audit": runtime_memory,
                     "loading_presentation": {"owner":"bootstrap", "native_renderer":False,
                                              "handoff":"display off before original initialization"},
                     "runtime_state_abi": {"bytes":32, "live_word_indices":[1],
                                           "reserved_zero_word_indices":[0,2,3,4,5,6,7]},
                     "bootstrap_clock_contract": bootstrap_clock,
                     "fs_cave_audit": fs_caves,
                     "statistics_cave_audit": statistics_cave,
                     "auxiliary_cave_audit": auxiliary_caves,
                     "selector_cache": selector_cache,
                     "audio_reuse": audio_reuse,
                     "demo_sequence_loop": demo_seq_report,
                     "fs_exports": [{"section":"."+name,"bytes":len(blob),"sha256":sha(blob),
                                     "address":symbols["_"+name+"_start"]["address"]}
                                    for name,blob in console_fs_exports.items()],
                     "extra_exports": [{"section":"."+name,"bytes":len(blob),"sha256":sha(blob),
                                        "address":symbols["_"+name+"_start"]["address"]}
                                       for name,blob in console_extra_exports.items()],
                     "cd_scratch_span": [0x002ff000,0x002ff800],
                     "control_pointer_hooks": [0x06004228,0x060068c8],
                     "crt_command_buffers_span": [symbols["_console_crt_mutable_start"]["address"],
                                                   symbols["_console_crt_mutable_end"]["address"]],
                     "overlay_bytes": len(console_overlay), "overlay_sha256": sha(console_overlay),
                     "overlay_fnv1a32": f"{fnv(console_overlay):08x}",
                     "overlay_span": [0x00200000,0x00210000], "overlay_entry": 0x00200010,
                     "bios_backup_driver_span": [0x00210000,0x00214000],
                     "bios_backup_workspace_span": [0x00214000,0x00216078],
                     "configuration_span": [0x06003e9e,0x06003ea6],
                     "attract_text_waits": 112, "save_device": "internal_backup_ram",
                     "save_filename": "TWC98OPTION"} if args.console_mode else None),
        "input_before_intback_extra_patches": 1 if args.input_before_intback else 0,
        "native_vblank_call_pc": 0x0605e74c if args.input_before_intback else 0x0605e780,
        "native_vblank_return_pc": 0x0605e750 if args.input_before_intback else 0x0605e784,
        "timing_begin_supported_commands": [0x00, 0x10, 0x11] if args.timing_begin else [],
        "timing_begin_slot_address": 0x06003d88 if args.timing_begin else None,
        "timing_begin_clock_alias": "_twc_timing_clock" if args.timing_begin else None,
        "timing_begin_backup_error_alias": "_twc_timing_backup_error" if args.timing_begin else None,
        "timing_full_supported_commands": [0x00, 0x01, 0x10, 0x11, 0x20, 0x21] if args.timing_full else [],
        "timing_full_slot_address": 0x06003d88 if args.timing_full else None,
        "timing_full_target_symbol": "_full_timing_service" if args.timing_full else None,
        "timing_full_target_address": symbols["_full_timing_service"]["address"] if args.timing_full else None,
        "timing_full_clock_address": symbols["_twc_native_frame_state"]["address"] + 36 if args.timing_full else None,
        "timing_full_backup_error_address": symbols["_twc_native_backup_state"]["address"] + 548 if args.timing_full else None,
        "timing_record_start_enabled": False,
        "start_edge_extra_patches": 1 if args.start_edge_latch else 0,
        "pending_start_report_offset": 68 if args.start_edge_latch and not args.action_edge_latch else None,
        "pending_action_report_offset": 68 if args.action_edge_latch else None,
        "compact_diagnostics": args.compact_diagnostics,
        "leaf_call_counters_enabled": not args.compact_diagnostics,
        "report_version": 5 if args.action_edge_latch else (4 if args.start_edge_latch else (3 if args.compact_diagnostics else 2)),
        "report_bytes": expected_report_bytes,
        "file_log_records": 1 if args.compact_diagnostics else 4,
        "game_adapter_extra_patches": 5 if args.game_adapters else 0,
        "explicit_trap_slot_offsets": TRAP_SLOT_OFFSETS,
        "trap_stub_layout": trap_layout,
        "retained_trap_slot_offsets": [stub["slot_offset"] for stub in trap_stubs],
        "trap_stubs": trap_stubs,
        "common_retail_slots_left_unchanged": [0x06000248, 0x06000250, 0x06000280, 0x06000300, 0x06000320, 0x06000344],
        "literal_scan_scope": "Only actual MOV.L PC-relative instruction encodings with exact literal XREF addresses are patched; no blanket address-value replacement. The full copy includes later-cleared upper cloned code. Non-PC-relative address construction is outside this patch inventory.",
        "resources": files, "resource_count": len(files), "expected_iso_file_count": len(files) + 7 + int(args.console_mode),
        "memory": {"retained_retail_kernel": [0x06000000, 0x06000B00], "resident_kernel": [0x06000D00, symbols['_kernel_end']['address']],
                   "private_stv_window": [0x06003D00, 0x06004000], "original_program_destination": [0x06004000, 0x060FC000],
                   "kernel_stage_transient": [0x00280000, 0x00280000 + len(kernel)], "full_program_stage_after_kernel_installed": [0x00200000, 0x002F8000],
                   "loader_report": [0x002FE000, 0x002FE100], "transition_stack_top": 0x002FEF00, "transition_code": [0x002FF000, 0x002FF000 + len(transfer)]},
        "preparation_is_not_runtime_execution": True}
    (HERE / "payload_manifest.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({"program_bytes": len(program), "kernel_bytes": len(kernel), "kernel_end": hex(symbols['_kernel_end']['address']),
                      "literal_patches": 50, "entry_patches": report["function_entry_patches"],
                      "game_adapter_patches": report["game_adapter_extra_patches"], "resources": len(files)}))


if __name__ == "__main__":
    main()
