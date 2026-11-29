#!/usr/bin/env python3
"""Read-only source audit of the remaining688 finish calls; no image edits."""
from pathlib import Path
import hashlib
import json
import re
import struct

HERE = Path(__file__).resolve().parent
BOOT = HERE.parents[1]
ROOT = BOOT.parents[1]
EPR_SHA = "01fffeb510af9b3d37ff0c702f91f12562096a091a81e8afe1cef30f5dec7f2c"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    raw = (ROOT / "intake_r02/recovered/epr20819.24").read_bytes()
    assert sha(raw) == EPR_SHA
    manifest = json.loads((BOOT / "payload_manifest.json").read_text())
    candidates = [
        (0x5d60, 0x20, "d1806312430be420", 0x5f64),
        (0x5e74, 0x21, "d13b6312430be421", 0x5f64),
        (0x5f54, 0x21, "d2036122410be421", 0x5f64),
        (0x6012, 0x20, "d15f6012400be420", 0x6190),
        (0x6378, 0x01, "d3136232420be401", 0x63c8),
    ]
    calls = []
    for start, command, signature, pool in candidates:
        data = raw[start:start + 8]
        assert data.hex() == signature
        load, dereference, jsr, delay = struct.unpack(">4H", data)
        assert load >> 12 == 13
        assert ((start + 4) & ~3) + (load & 255) * 4 == pool
        assert struct.unpack_from(">I", raw, pool)[0] == 0x06000688
        assert jsr & 0xf0ff == 0x400b and delay == 0xe400 | command
        assert (dereference & 0xf00f) == 0x6002
        calls.append({
            "selector": f"0x{command:02x}", "source_raw_offset": hex(start),
            "signature_runtime_start": f"0x{0x06000000 + start:08x}",
            "signature_bytes": data.hex(), "signature_sha256": sha(data),
            "call_pc": f"0x{0x06000000 + start + 4:08x}",
            "return_pc": f"0x{0x06000000 + start + 8:08x}",
            "original_slot_literal": f"0x{0x06000000 + pool:08x}",
            "current_private_slot": "0x06003d88",
            "argument": "R4 is set by the preserved JSR delay slot",
        })
    assert raw[0x5884:0x5888].hex() == "b1000009"
    assert raw[0x5a88:0x5aa4].hex() == "2fe6e305d2822fd62fc6ed00d18160d32fb62fa62f962f864f227ff0"
    assert raw[0x6380:0x6396].hex() == "84fc7f104f2668f669f66af66bf66cf66df6000b6ef6"
    pools = [p for p in manifest["patches"] if p.get("original_be32") == 0x06000688]
    source = ROOT / "native_cd_r03/boot_analysis/native_backup/twc_native_backup.c"
    old_measurement = json.loads((BOOT / "prototypes/full_timing_build/measurement.json").read_text())
    text = (BOOT / "build/kernel.map").read_text()
    boot_entry_bytes = int(re.search(r"^\s*\.text.entry\s+0x[0-9a-f]+\s+(0x[0-9a-f]+)", text, re.M).group(1), 16)
    report = {
        "schema": 1, "source_checked": True,
        "emulator_execution": False, "game_or_disc_modified": False,
        "source_epr_sha256": EPR_SHA, "native_component": str(source.relative_to(ROOT)),
        "native_component_sha256": sha(source.read_bytes()),
        "current_kernel_sha256": manifest["kernel_sha256"],
        "current_image_sha256": sha((BOOT / "game.bin").read_bytes()),
        "current_supported_selectors": ["00", "10", "11"],
        "remaining_selectors": ["01", "20", "21"],
        "calls": calls,
        "route": {
            "entry_call": "06005884 BSR06005a88; delay NOP",
            "flow_function": ["0x06005a88", "0x06006396"],
            "entry_signature": raw[0x5a88:0x5aa4].hex(),
            "epilogue_signature": raw[0x6380:0x6396].hex(),
            "player_closes": "Conditional paths depend on the mode at06097148, score comparisons and the result of060063d4; not every match necessarily closes a player timestamp.",
            "global_close": "Selector01 follows the statistic-publication loops and precedes this function's epilogue.",
        },
        "state_dependencies": {
            "canonical_clock": "TwcStvFrameState.clock_counter (+36)",
            "slot_guard": "window[0x50]==0; last_error cleared on valid slot,63c1 on invalid slot",
            "dirty_on_success": "window[0x53]=1",
            "01": {"timestamp": "window+0x240", "delta": "u32 now-start",
                   "accumulators": ["backup.elapsed_total (+544)", "backup.stats+22"],
                   "old_sparse_tokens": ["0x20183d54", "0x20183dac"]},
            "20/21": {"timestamp": "window+0x230/0x234", "delta": "u32 now-start",
                      "accumulator": "backup.stats+18 (old sparse20183da4)",
                      "maximum": "backup.stats+10 (old sparse20183d94)",
                      "minimum": "backup.stats+14 (old sparse20183d9c); replace zero or larger value"},
            "addition": "Exact BIOS predicate: result=old+delta; if old bit31 is1 and result bit31 is0, useffffffff; otherwise result.",
            "unaligned_statistics": "Selected u32 fields are offset2 modulo4; reuse endian-safe access, not unaligned SH2 MOV.L.",
            "additional_bss_required": 0,
            "separate_omission": "record_start/continue accounting is not linked. Do not reconstruct it from diagnostic counts after674 resets."
        },
        "existing_full_service_measurement": {
            "path": "prototypes/full_timing_build/measurement.json",
            "incremental_bytes": old_measurement["incremental_resident_bytes"],
            "resident_end": old_measurement["resident_end"],
            "excess_bytes": old_measurement["exceeds_reservation_by"],
            "includes_record_start": False,
        },
        "integration_options_not_implemented": [
            "Add only the first observed finish selector family while preserving begin00/10/11 and traps for the rest; measure before assuming it fits.",
            "Source-identical volatile FNV loops exist in kernel.c and adapters/twc_game_adapters.c; sharing needs measured call-overhead and semantic review, no savings counted yet.",
            f"One-shot .text.entry is{boot_entry_bytes}bytes. A12-byte high-RAM entry stub plus a boot-only body in the existing4KiB TRANSFER page could recover about{boot_entry_bytes-12}gross bytes, before link/layout overhead. This requires a separate split-link/copy-order/stack audit and is not implemented."
        ],
        "inventory_scope": {"pc_literal_pools": len(pools),
                            "pc_literal_xrefs": sum(len(p["xrefs"]) for p in pools),
                            "limit": "Audited PC-literal consumers and bounded control flow; no claim that every dynamically constructed service call is enumerated."}
    }
    (HERE / "audit.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({"source_checked": True, "pending_call_sites": len(calls),
                      "full_service_excess_bytes": report["existing_full_service_measurement"]["excess_bytes"],
                      "boot_only_entry_bytes": boot_entry_bytes, "output": str(HERE / "audit.json")}))


if __name__ == "__main__":
    main()
