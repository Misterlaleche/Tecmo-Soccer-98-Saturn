"""Recheck the exact-source, selector-only kit-cache ownership argument.

This is a scoped static audit, not a claim that the whole low-RAM interval is
unused in every scene. The gate includes the saved P1/P2 selector wait frame;
the same task entry subsequently runs the versus presentation.
"""
from pathlib import Path
import argparse
import hashlib
import json
import struct

HERE = Path(__file__).resolve().parent
SOURCE_SHA = "01fffeb510af9b3d37ff0c702f91f12562096a091a81e8afe1cef30f5dec7f2c"
RESERVATION = [0x002c0000, 0x002f0000]
SLOTS = [[0x002c0000 + i * 55668, 0x002c0000 + (i + 1) * 55668]
         for i in range(3)]
METADATA = [0x002effc0, 0x002effe0]
GATE = {"scene_address": 0x060792a5, "scene": 5,
        "task_address": 0x06078058, "status": 0x80,
        "entry": 0x060085e6, "saved_sp": 0x060c77a8,
        "stack_low": 0x060c7400, "saved_pr": [0x06051bb8, 0x06051d30]}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def u32(data, at):
    return struct.unpack_from(">I", data, at)[0]


def load_contract():
    return json.loads((HERE / "contracts/selector_cache_memory.json").read_text())


def texture_layout(data, palettes):
    if len(data) < 16:
        raise ValueError("Truncated texture resource")
    banks = u32(data, 8) if palettes else 0
    at = 12 + banks * 32 if palettes else 8
    if at + 4 > len(data):
        raise ValueError("Palette extent exceeds texture resource")
    count = u32(data, at)
    end = at + 4 + count * 4
    if end > len(data):
        raise ValueError("Descriptors exceed texture resource")
    for i in range(count):
        width, height, mode = struct.unpack_from(">HBB", data, at + 4 + i * 4)
        if not width or not height or not 1 <= mode <= 3:
            raise ValueError("Unsupported texture descriptor")
        numerator = width * height * 2
        if numerator % (1 << (mode - 1)):
            raise ValueError("Fractional texture byte count")
        end += numerator >> (mode - 1)
    if end != len(data):
        raise ValueError("Texture importer does not consume the exact file")
    return {"palette_banks": banks, "textures": count, "end": end}


def motion_layout(data):
    base = 0x00200000
    if len(data) < 16:
        raise ValueError("Truncated motion resource")
    table = u32(data, 8)
    offset = table - base
    if not 12 <= offset < len(data) or (len(data) - offset) % 4:
        raise ValueError("Motion table is outside its own resource")
    pointers = [u32(data, at) for at in range(offset, len(data), 4)]
    unique = sorted(set(pointers))
    intervals = []
    for p in unique:
        start = p - base
        if p < base + 12 or start + 2 > offset:
            raise ValueError("Motion frame pointer leaves the motion allocation")
        count = struct.unpack_from(">H", data, start)[0]
        end = p + 2 + count * 114
        if not count or end > table:
            raise ValueError("Motion frame stream crosses its table")
        intervals.append([p, end, count])
    if any(left[1] > right[0] for left, right in zip(intervals, intervals[1:])):
        raise ValueError("Motion frame streams overlap")
    return {"base": base, "end": base + len(data), "table": table,
            "table_entries": len(pointers), "unique_streams": len(unique),
            "maximum_stream_end": max(row[1] for row in intervals),
            "frame_stride": 114}


def cup_model_layout(data):
    base = 0x002a8000
    if len(data) < 32:
        raise ValueError("Truncated cup model")
    descriptor = u32(data, 8)
    offset = descriptor - base
    if not 12 <= offset <= len(data) - 20:
        raise ValueError("Cup descriptor leaves model allocation")
    points, point_count, polygons, polygon_count, attributes = struct.unpack_from(">5I", data, offset)
    if (points != base + 12 or points + point_count * 12 != polygons
            or polygons + polygon_count * 20 != attributes
            or attributes + polygon_count * 12 != descriptor
            or descriptor + 20 != base + len(data)):
        raise ValueError("Cup model arrays are not bounded by their own allocation")
    return {"base": base, "end": base + len(data), "points": point_count,
            "polygons": polygon_count, "descriptor": descriptor}


def cel_out_layout(data):
    base = 0x0028c000
    descriptor = u32(data, 8)
    offset = descriptor - base
    if offset != len(data) - 48:
        raise ValueError("CEL_OUT descriptor no longer terminates its allocation")
    pairs = [list(struct.unpack_from(">II", data, offset + i * 8)) for i in range(6)]
    intervals = []
    for i, (start, size) in enumerate(pairs):
        count = size * 2 if i < 3 else (size & 65535) * 32
        end = start + count
        if not base + 12 <= start < end <= descriptor:
            raise ValueError("CEL_OUT importer source leaves its allocation")
        intervals.append([start, end])
    if any(a[1] != b[0] for a, b in zip(intervals, intervals[1:])):
        raise ValueError("CEL_OUT segments are not the audited contiguous arrays")
    return {"base": base, "end": base + len(data), "descriptor": descriptor,
            "segments": intervals, "palette_shadow_span": [0x002ff800, 0x002fff80]}


def literal_candidates(epr):
    """Conservative linear MOV.L scan, including data misdecoded as opcodes.

    It is supporting evidence only. Guarded surrounding code/data provides
    the classification; this scan alone cannot exclude computed pointers.
    """
    rows = []
    for at in range(0x4000, 0x764d0, 2):
        op = struct.unpack_from(">H", epr, at)[0]
        if op >> 12 != 13:
            continue
        pool = ((at + 4) & ~3) + (op & 255) * 4
        value = u32(epr, pool)
        if RESERVATION[0] <= (value & 0x1fffffff) < RESERVATION[1]:
            rows.append({"raw_offset": at, "pool_raw_offset": pool, "value": value})
    return rows


def audit_selector_memory(epr, assets, contract=None):
    contract = load_contract() if contract is None else contract
    if len(epr) != 0x100000 or sha(epr) != SOURCE_SHA or contract["source_epr_sha256"] != SOURCE_SHA:
        raise ValueError("Selector memory requires the verified original program")
    for key, expected in (("reservation", RESERVATION), ("slots", SLOTS),
                          ("metadata", METADATA), ("gate", GATE)):
        if contract[key] != expected:
            raise ValueError("Selector reservation or lifetime changed: " + key)
    for row in contract["guards"]:
        at, size = row["raw_offset"], row["bytes"]
        expected = bytes.fromhex(row["expected_hex"])
        if (len(expected) != size or epr[at:at+size] != expected
                or sha(expected) != row["sha256"]):
            raise ValueError("Selector source guard differs: " + row["name"])
    inventory = literal_candidates(epr)
    if inventory != [{key: row[key] for key in ("raw_offset", "pool_raw_offset", "value")}
                     for row in contract["literal_candidates"]]:
        raise ValueError("Selector candidate pointer inventory differs")
    assets = Path(assets)
    resources = {}
    for row in contract["resources"]:
        data = (assets / row["name"]).read_bytes()
        if len(data) != row["bytes"] or sha(data) != row["sha256"]:
            raise ValueError("Selector original resource differs: " + row["name"])
        resources[row["name"]] = data
    kits = []
    for family in ("TEXTM", "TEXHM"):
        for number in range(19):
            name = f"{family}{number}.DAT"
            data = resources[name]
            layout = texture_layout(data, True)
            if layout != {"palette_banks": 3, "textures": 49, "end": 55668}:
                raise ValueError("Kit no longer has the exact shared allocation")
            kits.append({"name": name, "bytes": len(data), "sha256": sha(data), **layout})
    motion = motion_layout(resources["MOTION.DAT"])
    if (motion["table_entries"] != 178 or motion["unique_streams"] != 79
            or motion["table"] != 0x002857f0 or motion["end"] != 0x00285ab8):
        raise ValueError("Motion ownership changed")
    extras = {name: texture_layout(resources[name], False)
              for name in ("TEXGM.DAT", "CUP_CEL.DAT")}
    for row in contract["codec_ram_targets"]:
        data = (assets / row["name"]).read_bytes()
        begin, end = row["destination"], row["destination"] + len(data)
        if (len(data) != row["bytes"] or sha(data) != row["sha256"]
                or len(data) > row["capacity"]
                or not (0x00200000 <= begin < end <= 0x00300000
                        or 0x06000000 <= begin < end <= 0x06100000)):
            raise ValueError("Codec target is not the guarded ordinary RAM resource: " + row["name"])
    return {"schema": 1, "passed": True, "source_epr_sha256": SOURCE_SHA,
            "guards_checked": len(contract["guards"]), "reservation": RESERVATION,
            "slots": SLOTS, "cached_bytes": 3 * 55668, "metadata": METADATA,
            "resident_state_bytes": 4, "gate": GATE, "kits": kits,
            "motion": motion, "cup_model": cup_model_layout(resources["POL_CUP.DAT"]),
            "cel_out": cel_out_layout(resources["CEL_OUT.DAT"]), "other_textures": extras,
            "codec_ram_targets": contract["codec_ram_targets"],
            "literal_candidates": contract["literal_candidates"],
            "lifetime": contract["lifetime"], "limitations": contract["limitations"],
            "scope": "Static exact-source resource/importer audit; no emulator or physical-console execution"}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=HERE.parents[2])
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = audit_selector_memory((args.repo / "intake_r02/recovered/epr20819.24").read_bytes(),
                                   args.repo / "native_cd_r03/assets/filesystem")
    rendered = json.dumps(result, indent=2) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered)
    else:
        print(rendered, end="")
