"""Audit retired cartridge FS tails before placing persistent code/data there."""
from pathlib import Path
import hashlib
import json
import struct

HERE = Path(__file__).resolve().parent
SOURCE_SHA = "01fffeb510af9b3d37ff0c702f91f12562096a091a81e8afe1cef30f5dec7f2c"
FS_EXPORTS = (("console_fs_init",0x9620,0x96bc),
              ("console_fs_read",0x96c8,0x9764),
              ("console_fs_protected",0x9770,0x9884))
CAVES = [(lo,hi) for _,lo,hi in FS_EXPORTS]


def instruction_references(epr):
    result = []
    for at in range(0x4000,0x764d0,2):
        op = struct.unpack_from(">H",epr,at)[0]
        kind, target = None, None
        if op >> 12 == 13:
            kind, target = "MOV.L_PC", ((at+4)&~3)+4*(op&255)
        elif op >> 12 == 9:
            kind, target = "MOV.W_PC", at+4+2*(op&255)
        elif op >> 8 == 0xc7:
            kind, target = "MOVA", ((at+4)&~3)+4*(op&255)
        elif op >> 12 in (10,11):
            d = op & 4095
            if d & 2048: d -= 4096
            kind, target = ("BRA" if op >> 12 == 10 else "BSR"), at+4+2*d
        elif op >> 8 in (0x89,0x8b,0x8d,0x8f):
            d = op & 255
            if d & 128: d -= 256
            kind, target = "COND", at+4+2*d
        if target is not None and any(lo <= target < hi for lo,hi in CAVES):
            result.append({"raw_offset":at,"opcode":op,"kind":kind,"target_raw":target})
    return result


def pointer_references(epr):
    result = []
    for at in range(0,len(epr)-3,2):
        value = struct.unpack_from(">I",epr,at)[0]
        if value >> 29 > 1: continue  # Actual P0/P1 address values, not purge spaces.
        target = (value & 0x1fffffff)-0x06000000
        if any(lo <= target < hi for lo,hi in CAVES):
            result.append({"raw_offset":at,"value":value,"target_raw":target})
    return result


def audit_fs_caves(epr, contract=None):
    if len(epr) != 0x100000 or hashlib.sha256(epr).hexdigest() != SOURCE_SHA:
        raise ValueError("FS caves require the verified World Cup source")
    if contract is None:
        contract = json.loads((HERE / "contracts/fs_caves.json").read_text())
    if (contract["source_epr_sha256"] != SOURCE_SHA
            or [(r["start_raw"],r["end_raw"]) for r in contract["caves"]] != CAVES):
        raise ValueError("FS cave reservation changed")
    if [(r["raw_offset"], r["bytes"]) for r in contract["guards"]] != [
            (0x94cc, 328), (0x9614, 624), (0x9884, 30), (0x4000, 88), (0x8e88, 1604)]:
        raise ValueError("FS cave guard contract is incomplete")
    entries = [(0x9614, "_twc_fs_init"), (0x96bc, "_twc_fs_read"),
               (0x9764, "_twc_fs_read_protected")]
    if [(r["raw_offset"], r["symbol"]) for r in contract["required_prepared_entries"]] != entries:
        raise ValueError("FS cave entry contract is incomplete")
    for row in contract["required_prepared_entries"]:
        at = row["raw_offset"]
        if (row["original_hex"] != epr[at:at+12].hex()
                or row["jump_prefix_hex"] != "d001402b00090009"):
            raise ValueError("FS cave entry contract changed")
    if [(r["load_raw"], r["literal_raw"], r["false_instruction_raw"])
            for r in contract["literal_pool_classification"]] != [
            (0x94d2,0x95d8,0x95da), (0x94d8,0x95dc,0x95de),
            (0x94dc,0x95e0,0x95e2), (0x94e2,0x95e4,0x95e6),
            (0x9568,0x95fc,0x95fe), (0x9584,0x960c,0x960e)]:
        raise ValueError("FS cave literal classification is incomplete")
    for row in contract["guards"]:
        lo, size = row["raw_offset"], row["bytes"]
        data = bytes.fromhex(row["expected_hex"])
        if (size != len(data) or epr[lo:lo+size] != data
                or hashlib.sha256(data).hexdigest() != row["sha256"]):
            raise ValueError("FS cave source preimage changed: " + row["name"])
    instructions, pointers = instruction_references(epr), pointer_references(epr)
    if instructions != contract["instruction_references"] or pointers != contract["pointer_references"]:
        raise ValueError("FS cave reference inventory changed")
    outside = [r for r in instructions if not 0x9614 <= r["raw_offset"] < 0x9884]
    retired_console = {0x9376,0x94b6}
    literal_halves = {0x95da,0x95de,0x95e2,0x95e6,0x95fe,0x960e}
    if {r["raw_offset"] for r in outside} != retired_console | literal_halves:
        raise ValueError("Unclassified live FS cave instruction reference")
    if any(not 0x764d0 <= r["raw_offset"] < 0xfc000 for r in pointers):
        raise ValueError("Persistent pointer into a retired FS function")
    # The table adapters only read a0000..d8000. The apparent upper-clone
    # pointers lie beyond that input and their high-RAM copies are boot BSS.
    if any(0xa0000 <= r["raw_offset"] < 0xd8000 for r in pointers):
        raise ValueError("Runtime table input contains a cave pointer")
    helper_calls = [r["raw_offset"] for r in instructions if r["target_raw"] == 0x9698]
    if helper_calls != [0x96f4,0x979c]:
        raise ValueError("Original FS name helper still has an external caller")
    for row in contract["literal_pool_classification"]:
        pc, literal = row["load_raw"], row["literal_raw"]
        op = struct.unpack_from(">H",epr,pc)[0]
        if op >> 12 != 13 or ((pc+4)&~3)+4*(op&255) != literal:
            raise ValueError("Preceding function no longer identifies its data literal")
    return {"schema":1,"passed":True,"source_epr_sha256":SOURCE_SHA,
            "caves":contract["caves"],"total_bytes":sum(hi-lo for lo,hi in CAVES),
            "retained_entry_prefix_bytes":12,"guards_checked":len(contract["guards"]),
            "external_candidates_classified":len(outside),
            "upper_clone_pointers_retired_by_BSS":len(pointers),
            "original_helper_callers_retired":helper_calls,
            "required_prepared_entries":contract["required_prepared_entries"],
            "scope":"Exact original code/data and pointer inventory; all three FS entries must be replaced before these tails are used"}
