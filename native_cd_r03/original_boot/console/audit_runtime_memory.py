"""Recheck the original allocators and the consumed TRANSFER reservation.

The empty pointer inventory is supporting evidence. The byte-count proof is
the guarded ACCT decoder's five loops and the bounded CAPA DMA. The original
palette bank at 002ff800 remains live and is deliberately not reclaimed.
"""
from pathlib import Path
import argparse
import hashlib
import json
import struct

HERE = Path(__file__).resolve().parent
SOURCE_SHA = "01fffeb510af9b3d37ff0c702f91f12562096a091a81e8afe1cef30f5dec7f2c"
RUNTIME_START, RUNTIME_END = 0x002f6648, 0x002f7000
SCRATCH_START, SCRATCH_END = 0x002ff000, 0x002ff800
CARRIER_START, CARRIER_END = 0xfa000, 0xfa9b8


def load_contract():
    return json.loads((HERE / "contracts/runtime_memory.json").read_text())


def sha(data):
    return hashlib.sha256(data).hexdigest()


def pointer_offsets(epr, begin, end):
    """Conservative halfword-aligned u32 scan, including physical aliases."""
    return [at for at in range(0, len(epr)-3, 2)
            if begin <= (struct.unpack_from(">I", epr, at)[0] & 0x1fffffff) < end]


def audit_runtime_memory(epr, contract=None):
    contract = load_contract() if contract is None else contract
    if len(epr) != 0x100000 or sha(epr) != SOURCE_SHA:
        raise ValueError("Runtime memory requires the verified World Cup program")
    if contract["source_epr_sha256"] != SOURCE_SHA:
        raise ValueError("Runtime memory source identity differs")
    expected = {"runtime_span": [RUNTIME_START, RUNTIME_END],
                "scratch_span": [SCRATCH_START, SCRATCH_END],
                "carrier_raw_span": [CARRIER_START, CARRIER_END]}
    if any(contract[key] != value for key, value in expected.items()):
        raise ValueError("Runtime memory reservation changed without a new proof")
    for row in contract["guards"]:
        at, size = row["raw_offset"], row["bytes"]
        original = bytes.fromhex(row["expected_hex"])
        if (len(original) != size or not 0 <= at < at+size <= len(epr)
                or epr[at:at+size] != original or sha(original) != row["sha256"]):
            raise ValueError("Runtime allocator preimage differs: " + row["name"])
    word = lambda at: struct.unpack_from(">H", epr, at)[0]
    long = lambda at: struct.unpack_from(">I", epr, at)[0]
    # The complete decoder is guarded, including back-edges, increments,
    # destination stores, preserved R4, and the reused loop-count registers.
    if (word(0x3feda) != 0xe712 or word(0x3ff7a) != 0xee21
            or word(0x3ffa6) != 0xe010 or word(0x3ffe2) != 0xed20):
        raise ValueError("ACCT immediate loop bounds differ")
    width, players, shared = word(0x40018), word(0x3feda) & 255, word(0x3ff7a) & 255
    blocks = [(players, width), (players, width), (shared, width),
              (players, word(0x3ffa6) & 255), (shared, word(0x3ffe2) & 255)]
    acct_start = long(0x40028)
    acct_bytes = sum(rows * size for rows, size in blocks)
    capa_start, capa_size = long(0x400b8), long(0x400b4)
    if (acct_start != 0x002f0000 or acct_start+acct_bytes != RUNTIME_START
            or capa_start != RUNTIME_END or capa_start+capa_size != SCRATCH_START):
        raise ValueError("ACCT/CAPA bounded allocation no longer leaves this gap")
    inventories = {}
    for name, begin, end in (("runtime", RUNTIME_START, RUNTIME_END),
                             ("scratch", SCRATCH_START, SCRATCH_END),
                             ("carrier", 0x06000000+CARRIER_START, 0x06000000+CARRIER_END),
                             ("palette", SCRATCH_END, 0x00300000)):
        inventories[name] = pointer_offsets(epr, begin, end)
        if inventories[name] != contract["pointer_offsets"][name]:
            raise ValueError("Original pointer inventory differs: " + name)
    if inventories["palette"] != [0x3b6dc, 0x3ce4c]:
        raise ValueError("The live palette-bank exclusion was lost")
    carrier = epr[CARRIER_START:CARRIER_END]
    if (len(carrier) != RUNTIME_END-RUNTIME_START or any(x != 255 for x in carrier)
            or sha(carrier) != contract["carrier_original_sha256"]):
        raise ValueError("Runtime carrier is not the audited original FF span")
    if not (long(0x403c) <= 0x06000000+CARRIER_START < 0x06000000+CARRIER_END <= long(0x4040)):
        raise ValueError("Original startup does not retire the carrier as BSS")
    return {"schema": 1, "passed": True, "source_epr_sha256": SOURCE_SHA,
            "guards_checked": len(contract["guards"]),
            "acct": {"start": acct_start, "bytes": acct_bytes,
                     "end": acct_start+acct_bytes, "blocks_rows_and_bytes": blocks},
            "runtime_span": [RUNTIME_START, RUNTIME_END],
            "capa_span": [capa_start, capa_start+capa_size],
            "scratch_span": [SCRATCH_START, SCRATCH_END],
            "carrier_raw_span": [CARRIER_START, CARRIER_END],
            "carrier_original_sha256": sha(carrier),
            "palette_span_start": SCRATCH_END,
            "palette_pointer_offsets": inventories["palette"],
            "pointer_offsets": inventories,
            "lifetime": contract["lifetime"],
            "scope": "Exact-source static allocator proof; no emulator or physical-console execution"}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("epr", type=Path)
    args = parser.parse_args()
    print(json.dumps(audit_runtime_memory(args.epr.read_bytes()), indent=2))
