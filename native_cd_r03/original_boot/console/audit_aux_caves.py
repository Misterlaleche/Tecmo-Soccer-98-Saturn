"""Audit small original spans retired by existing console/FS/table hooks.

No new behavior is disabled here. Code/data reference inventories include
false instruction decodes, which are explicitly classified in the contract.
The copied original ACCT/CAPA decoders remain live and are not reservations.
"""
from pathlib import Path
import argparse
import hashlib
import importlib.util
import json
import struct

HERE = Path(__file__).resolve().parent
SOURCE_SHA = "01fffeb510af9b3d37ff0c702f91f12562096a091a81e8afe1cef30f5dec7f2c"
SPANS = [("credit_strings", 0x64930, 0x649a4),
         ("fs_error_string", 0x649ac, 0x649bc),
         ("acct_copy_tail", 0x9ad4, 0x9aec),
         ("capa_copy_tail", 0x9af8, 0x9b10),
         ("table_copy_pool", 0x9b2c, 0x9b48),
         ("statistics_pool_a", 0x6d6e, 0x6d78),
         ("statistics_pool_b", 0x6d7c, 0x6d98)]


def sha(data):
    return hashlib.sha256(data).hexdigest()


def references(epr, lo, hi):
    pointers, pc_relative = [], []
    for at in range(0, len(epr)-3, 2):
        value = struct.unpack_from(">I", epr, at)[0]
        if 0x06000000+lo <= (value & 0x1fffffff) < 0x06000000+hi:
            pointers.append({"raw_offset": at, "value": value})
    for at in range(0x4000, 0x764d0, 2):
        if lo <= at < hi:
            continue
        op = struct.unpack_from(">H", epr, at)[0]
        target, kind = -1, ""
        if op >> 12 in (10, 11):
            disp = op & 4095
            target = at + 4 + 2 * (disp-4096 if disp & 2048 else disp)
            kind = "BSR" if op >> 12 == 11 else "BRA"
        elif op >> 8 in (0x89, 0x8b, 0x8d, 0x8f):
            disp = op & 255
            target = at + 4 + 2 * (disp-256 if disp & 128 else disp)
            kind = "COND"
        elif op >> 12 == 13 or op >> 8 == 0xc7:
            target = ((at+4) & ~3) + (op & 255) * 4
            kind = "MOV.L_PC" if op >> 12 == 13 else "MOVA"
        elif op >> 12 == 9:
            target = at + 4 + (op & 255) * 2
            kind = "MOV.W_PC"
        if lo <= target < hi:
            pc_relative.append({"raw_offset": at, "opcode": op,
                                "kind": kind, "target_raw": target})
    return {"pointers": pointers, "pc_relative": pc_relative}


def audit_aux_caves(epr, prepared=None):
    contract = json.loads((HERE / "contracts/retired_aux_data.json").read_text())
    if len(epr) != 0x100000 or sha(epr) != SOURCE_SHA or contract["source_epr_sha256"] != SOURCE_SHA:
        raise ValueError("Auxiliary caves require the verified original program")
    if [(r["name"], r["start_raw"], r["end_raw"]) for r in contract["spans"]] != SPANS:
        raise ValueError("Auxiliary reservation changed without a new proof")
    for row in contract["guards"]:
        at, size = row["raw_offset"], row["bytes"]
        before = bytes.fromhex(row["expected_hex"])
        if len(before) != size or epr[at:at+size] != before or sha(before) != row["sha256"]:
            raise ValueError("Auxiliary preimage changed: " + row["name"])
    for row in contract["spans"]:
        lo, hi = row["start_raw"], row["end_raw"]
        if references(epr, lo, hi) != row["references"]:
            raise ValueError("Auxiliary reference inventory differs: " + row["name"])
    # Reuse the independent proof that582a is the sole live statistics
    # caller, rather than assuming the private pool is dead from its bytes.
    spec=importlib.util.spec_from_file_location("aux_statistics_proof",HERE/"audit_statistics_cave.py")
    statistics=importlib.util.module_from_spec(spec);spec.loader.exec_module(statistics)
    parent=statistics.audit_statistics_cave(epr)
    pool=contract["statistics_pool"]
    required_nop={"raw_offset":0x582a,"bytes":6,"hex":"000900090009"}
    if (pool["retired_parent_span"]!=[0x6c64,0x6d1a] or pool["new_bytes"]!=38
            or pool["required_prepared_nop"]!=required_nop
            or parent["required_prepared_nop"]!=required_nop):
        raise ValueError("Statistics private-pool retirement scope changed")
    literal_halves=[(0x6b06,0x6b04,0x0600a146,[0x6a40]),
                    (0x6c3e,0x6c3c,0x060792a5,[0x6b60,0x6bd4])]
    if [(r["false_instruction_raw"],r["literal_raw"],r["value"],r["load_raw"])
            for r in pool["false_literal_halves"]]!=literal_halves:
        raise ValueError("Statistics external literal classification changed")
    for _,literal,value,loads in literal_halves:
        if struct.unpack_from(">I",epr,literal)[0]!=value:
            raise ValueError("Statistics apparent instruction is not its guarded literal")
        for at in loads:
            op=struct.unpack_from(">H",epr,at)[0]
            if op>>12!=13 or ((at+4)&~3)+4*(op&255)!=literal:
                raise ValueError("Statistics literal consumer differs")
    outside=[]
    for row in contract["spans"][-2:]:
        if row["references"]["pointers"]:
            raise ValueError("Statistics private pool has a persistent pointer")
        outside.extend(r["raw_offset"] for r in row["references"]["pc_relative"]
                       if not 0x6c64<=r["raw_offset"]<0x6d1a)
    if outside!=[0x6b06,0x6c3e]:
        raise ValueError("Unclassified external statistics-pool reference")
    shared={"raw_offset":0x6d78,"value":0x0603c7e0,"consumers":[0x6c84,0x6d50],
            "live_consumer":0x6d50,"live_instruction_hex":"d309"}
    consumers=[]
    for at in range(0x4000,0x764d0,2):
        op=struct.unpack_from(">H",epr,at)[0]
        if op>>12==13 and ((at+4)&~3)+4*(op&255)==0x6d78:consumers.append(at)
    if (pool["shared_literal"]!=shared or consumers!=shared["consumers"]
            or epr[0x6d78:0x6d7c]!=bytes.fromhex("0603c7e0")
            or epr[0x6d50:0x6d52]!=bytes.fromhex("d309")):
        raise ValueError("Statistics live shared literal proof changed")
    prepared_verified = False
    if prepared is not None:
        if len(prepared) != 0xfc000-0x4000:
            raise ValueError("Expected the bounded prepared PROGRAM image")
        for row in contract["required_retired_entries"]:
            off = row["raw_offset"]-0x4000
            target = struct.unpack_from(">I", prepared, off+8)[0]
            if (prepared[off:off+8] != bytes.fromhex("d001402b00090009")
                    or target & 1 or not 0x06000d00 <= target < 0x06003d00):
                raise ValueError("Required original entry is still active: " + row["symbol"])
        # Existing console feature replaces all credit bodies with its
        # resident module, retaining an RTS at the sole redirected entry.
        if (prepared[0x8e88-0x4000:0x8e8c-0x4000] != bytes.fromhex("000b0009")
                or prepared[0x8e88-0x4000:0x94cc-0x4000] == epr[0x8e88:0x94cc]):
            raise ValueError("Original credit renderers were not retired")
        for row in contract["required_credit_callers"]:
            at = row["raw_offset"]
            op = struct.unpack_from(">H", prepared, at-0x4000)[0]
            disp = (0x8e88-at-4)//2
            expected = (0xb000 if row["kind"] == "BSR" else 0xa000) | (disp & 4095)
            if op != expected:
                raise ValueError("An original credit caller remains active")
        poll_targets = [struct.unpack_from(">I", prepared, at-0x4000)[0]
                        for at in contract["required_poll_pointer_offsets"]]
        if (len(set(poll_targets)) != 1 or poll_targets[0] & 1
                or not 0x06008e8c <= poll_targets[0] < 0x06009480):
            raise ValueError("An original idle poll still reaches retired credit code")
        if prepared[0x582a-0x4000:0x5830-0x4000]!=bytes.fromhex(required_nop["hex"]):
            raise ValueError("Statistics caller must be NOP before private-pool reuse")
        if (prepared[0x6d78-0x4000:0x6d7c-0x4000]!=epr[0x6d78:0x6d7c]
                or prepared[0x6d50-0x4000:0x6d52-0x4000]!=epr[0x6d50:0x6d52]):
            raise ValueError("Statistics shared literal or live consumer changed")
        prepared_verified = True
    return {"schema": 1, "passed": True, "source_epr_sha256": SOURCE_SHA,
            "total_bytes": sum(hi-lo for _, lo, hi in SPANS),
            "spans": contract["spans"], "guards_checked": len(contract["guards"]),
            "required_retired_entries": contract["required_retired_entries"],
            "statistics_pool":{"new_bytes":38,"false_instruction_offsets":outside,
                               "shared_literal_consumers":consumers,
                               "required_prepared_nop":required_nop},
            "prepared_retirement_verified": prepared_verified,
            "limitations": contract["limitations"],
            "scope": "Static exact-source retirement audit; integration still has to place and verify exports"}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=HERE.parents[2])
    parser.add_argument("--prepared", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = audit_aux_caves((args.repo / "intake_r02/recovered/epr20819.24").read_bytes(),
                             args.prepared.read_bytes() if args.prepared else None)
    rendered = json.dumps(result, indent=2) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered)
    else:
        print(rendered, end="")
