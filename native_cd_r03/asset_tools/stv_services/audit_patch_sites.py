#!/usr/bin/env python3
"""Verify known Tecmo ST-V references and produce a data-only patch manifest.

This script does not modify the EPR, BIOS, native kernel, or original game.
The call-site inventory came from the parent's bounded program audit; it is
not a claim of complete control-flow recovery or that these are the only
indirect references in the game.
"""
import argparse
import hashlib
import json
from pathlib import Path


SITES = {
    0x610: [0x5e77c],
    0x628: [0x402a],
    0x634: [0x5070],
    0x63c: [0x4a94, 0x4b48, 0x4e4c, 0x89e4, 0x8a5c],
    0x640: [0x5ada, 0x5b90, 0x5d6e, 0x5e80, 0x6076, 0x60bc, 0x61b4],
    0x644: [0x4a2c, 0x4a78, 0x4aaa, 0x4b5e, 0x4e5c, 0x89f0, 0x8a6c, 0x8a84],
    0x664: [0x8aca, 0x8bd8, 0x8cfe, 0x8d72],
    0x668: [0x415a],
    0x66c: [0x576c, 0x8ab4, 0x8bc8, 0x8cc8],
    0x674: [0x4ae2],
    0x688: [0x5898, 0x58f0, 0x5912, 0x5d60, 0x5e74, 0x5f54,
            0x6012, 0x604a, 0x6068, 0x6158, 0x61a8, 0x6378],
    0x728: [0x5dc0c],
    0x798: [0x50d4],
}


def main():
    here = Path(__file__).resolve().parent
    workspace = here.parents[2]
    ap = argparse.ArgumentParser()
    ap.add_argument("--epr", type=Path, default=workspace / "intake_r02/recovered/epr20819.24")
    ap.add_argument("--window", type=lambda v: int(v, 0), default=0x06003d00)
    ap.add_argument("--output", type=Path, default=here / "patch_manifest.json")
    args = ap.parse_args()
    data = args.epr.read_bytes()
    assert len(data) == 0x100000
    assert hashlib.sha1(data).hexdigest() == "f66cc955181720661a0334fe67fa5750ddf9758b"
    assert args.window & 3 == 0
    patches = {}
    references = []
    for slot, sites in SITES.items():
        old = 0x06000000 + slot
        new = args.window + slot - 0x600
        for site in sites:
            op = int.from_bytes(data[site:site + 2], "big")
            assert op >> 12 == 13, (slot, site, hex(op))
            pool = ((site + 4) & ~3) + (op & 255) * 4
            actual = int.from_bytes(data[pool:pool + 4], "big")
            assert actual == old, (slot, site, pool, hex(actual))
            if pool in patches:
                assert patches[pool]["expected_be32"] == f"0x{old:08x}"
            else:
                patches[pool] = {
                    "epr_offset": f"0x{pool:06x}",
                    "loaded_address": f"0x{0x06000000 + pool:08x}",
                    "expected_be32": f"0x{old:08x}",
                    "replacement_be32": f"0x{new:08x}",
                    "kind": "data_alias" if slot >= 0x700 else "service_slot_pointer",
                    "referencing_instruction_offsets": [],
                }
            patches[pool]["referencing_instruction_offsets"].append(f"0x{site:06x}")
            references.append({"instruction": f"0x{0x06000000 + site:08x}",
                               "literal_address": f"0x{0x06000000 + pool:08x}",
                               "old_slot_or_data": f"0x{old:08x}"})
    # R10 derives 660 as (literal668)-8. Preserve private-table adjacency.
    assert int.from_bytes(data[0x415e:0x4160], "big") == 0x6a93
    assert int.from_bytes(data[0x4162:0x4164], "big") == 0x7af8
    assert args.window + 0x68 - 8 == args.window + 0x60
    result = {
        "epr_sha1": hashlib.sha1(data).hexdigest(),
        "epr_sha256": hashlib.sha256(data).hexdigest(),
        "original_window": ["0x06000600", "0x06000900"],
        "private_window": [f"0x{args.window:08x}", f"0x{args.window + 0x300:08x}"],
        "instruction_reference_count": len(references),
        "unique_literal_patch_count": len(patches),
        "patches": [patches[p] for p in sorted(patches)],
        "derived_reference": {
            "slot": "0x06000660", "derived_from": "0x06000668",
            "mov_r9_r10_at": "0x0600415e", "add_minus8_r10_at": "0x06004162",
            "indirect_call_at": "0x06004184", "required_table_separation": 8,
        },
        "direct_data_contracts": {
            "0x06000728": "Game reads signed word at0605dc12, complements it, passes to060624a6.",
            "0x06000798": "Game reads BE32 at060050dc, tests mask0x40; preserve four bytes through079b.",
        },
        "limits": ["Data-only relocation list; script does not patch files.",
                   "Known call-site inventory, not exhaustive static reachability proof.",
                   "Private state initialization and unimplemented service contracts remain required."]
    }
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({k: result[k] for k in ("epr_sha1", "instruction_reference_count", "unique_literal_patch_count")}, indent=2))


if __name__ == "__main__":
    main()
