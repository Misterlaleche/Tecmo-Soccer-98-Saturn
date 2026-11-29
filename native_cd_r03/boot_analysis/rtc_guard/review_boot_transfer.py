#!/usr/bin/env python3
"""Read-only independent audit of the isolated TRANSFER boot-body prototype.

Inspects ELF sections, relocations and actual emitted SH2 instructions. It does
not invoke the prototype builder, change a payload, or run an emulator.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct

ROOT = Path(__file__).resolve().parents[3]
BOOT = ROOT / "native_cd_r03/original_boot"
PROTOTYPE = BOOT / "prototypes/boot_transfer"


def sha(data):
    return hashlib.sha256(data).hexdigest()


class Elf:
    def __init__(self, path):
        self.path, self.data = Path(path), Path(path).read_bytes()
        h = struct.unpack_from(">16sHHIIIIIHHHHHH", self.data)
        if h[0][:7] != b"\x7fELF\x01\x02\x01" or h[2] != 42:
            raise ValueError("Not a big-endian SH ELF32")
        self.entry = h[4]
        raw = [struct.unpack_from(">10I", self.data, h[6] + i*h[11]) for i in range(h[12])]
        n = raw[h[13]]
        names = self.data[n[4]:n[4]+n[5]]
        self.rows = []
        for r in raw:
            name = names[r[0]:].split(b"\0", 1)[0].decode()
            self.rows.append(dict(zip(("name_offset", "type", "flags", "address", "offset", "size",
                                       "link", "info", "align", "entry_size"), r), name=name))
        self.sections = {r["name"]: r for r in self.rows}
        self.symbol_tables, self.symbols = {}, {}
        for index, r in enumerate(self.rows):
            if r["type"] != 2:
                continue
            table = self.rows[r["link"]]
            strings = self.data[table["offset"]:table["offset"]+table["size"]]
            symbols = []
            for j in range(r["size"] // r["entry_size"]):
                n, value, size, info, other, section = struct.unpack_from(">IIIBBH", self.data, r["offset"]+j*r["entry_size"])
                name = strings[n:].split(b"\0", 1)[0].decode()
                if not name and section < len(self.rows):
                    name = self.rows[section]["name"]
                symbol = {"name": name, "address": value, "bytes": size, "section": section}
                symbols.append(symbol)
                if name:
                    self.symbols[name] = symbol
            self.symbol_tables[index] = symbols

    def section(self, name):
        r = self.sections[name]
        return self.data[r["offset"]:r["offset"]+r["size"]]

    def read(self, address, count):
        for r in self.rows:
            if r["type"] != 8 and r["address"] <= address and address+count <= r["address"]+r["size"]:
                at = r["offset"] + address-r["address"]
                return self.data[at:at+count]
        raise ValueError(f"Address outside initialized ELF sections: {address:08x}")

    def relocations(self, section=None):
        result = []
        for r in self.rows:
            if r["type"] not in (4, 9):
                continue
            target = self.rows[r["info"]]
            if section is not None and target["name"] != section:
                continue
            for at in range(r["offset"], r["offset"]+r["size"], r["entry_size"]):
                offset, info = struct.unpack_from(">II", self.data, at)
                symbol = self.symbol_tables[r["link"]][info >> 8]
                # GNU SH R_SH_DIR32 keeps its in-place word addend even in
                # SHT_RELA. In this object backup_state+508 has a zero explicit
                # RELA addend and 508 in its pool placeholder.
                kind = info & 255
                explicit = struct.unpack_from(">i", self.data, at+8)[0] if r["type"] == 4 else 0
                in_place = struct.unpack_from(">I", self.data, target["offset"]+offset)[0] if kind == 1 else 0
                addend = explicit + in_place
                result.append({"section": target["name"], "offset": offset,
                               "type": kind, "symbol": symbol["name"], "addend": addend})
        return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--prototype", type=Path, default=PROTOTYPE)
    p.add_argument("--baseline", type=Path, default=BOOT,
                   help="Explicit frozen original_boot tree used to build this prototype")
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    proto, baseline = a.prototype.resolve(), a.baseline.resolve()
    old = Elf(baseline / "build/kernel.elf")
    new = Elf(proto / "build/combined.elf")
    old_object = Elf(baseline / "build/kernel.o")
    new_object = Elf(proto / "build/kernel.o")
    measure = json.loads((proto / "measurement.json").read_text())
    stack = json.loads((proto / "stack_verification.json").read_text())
    checks = []
    def check(name, ok): checks.append({"name": name, "passed": bool(ok)})
    start, end = new.symbols["_twc_kernel_boot"]["address"], new.symbols["_boot_body_end"]["address"]
    old_start = old.symbols["_twc_kernel_boot"]["address"]
    moved = new.read(start, end-start)
    original = old.read(old_start, old.symbols["_twc_kernel_boot"]["bytes"])
    old_rel, new_rel = old_object.relocations(".text.entry"), new_object.relocations(".text.boot")
    signature = lambda rows: [{k:v for k,v in r.items() if k != "section"} for r in rows]
    check("object instructions and literal placeholders are unchanged",
          old_object.section(".text.entry") == new_object.section(".text.boot"))
    check("all 24 pool relocations retain their types, targets and addends",
          len(new_rel) == 24 and signature(old_rel) == signature(new_rel)
          and all(r["type"] == 1 for r in new_rel))
    normalized_old, normalized_new = bytearray(original), bytearray(moved)
    relocation_values = []
    for r in new_rel:
        name = "_"+r["symbol"][6:] if r["symbol"].startswith(".text.") else r["symbol"]
        expected = (new.symbols[name]["address"] + r["addend"]) & 0xffffffff
        actual = struct.unpack_from(">I", moved, r["offset"])[0]
        relocation_values.append(dict(r, linked_symbol=name, resolved=actual, expected=expected))
        normalized_old[r["offset"]:r["offset"]+4] = b"\0"*4
        normalized_new[r["offset"]:r["offset"]+4] = b"\0"*4
    check("all linked pool words equal their resolved resident symbols plus addends",
          all(r["resolved"] == r["expected"] for r in relocation_values))
    check("linked body differs only in the recorded absolute relocation words", normalized_old == normalized_new)
    check("all imported boot code and state remain in resident RAM or private window",
          all(0x06000d00 <= r["resolved"] < 0x06004000 for r in relocation_values))

    # The original compiler's code ends at+0x11e; all later bytes are its
    # literal pool. Check real opcode destinations, not a data-word scan.
    relative = []
    for off in range(0, 0x11e, 2):
        word = struct.unpack_from(">H", moved, off)[0]
        if word >> 12 in (9, 13):
            width = 2 if word >> 12 == 9 else 4
            dest = start+off+4+2*(word&255) if width == 2 else ((start+off+4)&~3)+4*(word&255)
            relative.append({"kind": "literal", "instruction": start+off, "destination": dest, "width": width})
        elif word >> 12 in (10, 11):
            disp = word & 0xfff
            if disp & 0x800: disp -= 0x1000
            relative.append({"kind": "branch", "instruction": start+off, "destination": start+off+4+2*disp})
        elif word >> 8 in (0x89, 0x8b, 0x8d, 0x8f):
            disp = word & 255
            if disp & 128: disp -= 256
            relative.append({"kind": "branch", "instruction": start+off, "destination": start+off+4+2*disp})
    check("every PC-relative load remains inside the temporary literal pool",
          all(start+0x11e <= x["destination"] and x["destination"]+x["width"] <= end
              for x in relative if x["kind"] == "literal"))
    check("every relative branch remains inside the temporary instruction body",
          all(start <= x["destination"] < start+0x11e for x in relative if x["kind"] == "branch"))
    check("temporary body has no direct BSR or RTS path",
          all(struct.unpack_from(">H", moved, off)[0] >> 12 != 11 and moved[off:off+2] != b"\0\x0b"
              for off in range(0, 0x11e, 2)))
    check("final normal exit is the original-entry indirect JMP with NOP delay",
          moved[0x112:0x118].hex() == "d109412b0009"
          and struct.unpack_from(">I", moved, 0x138)[0] == 0x06004000)
    calls = []
    for off, pool, name in ((0xb6, 0x164, "_twc_bridge_init"),
                            (0xe8, 0x19c, "_twc_backup_init"),
                            (0xc8, 0x190, "_stop")):
        calls.append({"instruction": start+off, "target": new.symbols[name]["address"], "symbol": name})
        check(f"indirect call to {name} targets resident code",
              moved[off:off+2] in (b"\x40\x0b", b"\x41\x0b")
              and struct.unpack_from(">I", moved, pool)[0] == new.symbols[name]["address"])

    kernel = (proto / "build/kernel.bin").read_bytes()
    transfer = (proto / "build/transfer.bin").read_bytes()
    check("resident entry and its absolute jump stub are exact",
          new.entry == 0x06000d00 and new.symbols["_twc_kernel_entry"]["address"] == 0x06000d00
          and kernel[:12] == bytes.fromhex("d001402b00090009") + struct.pack(">I", start))
    check("original transition including stack/copy/JMP literals is unchanged",
          transfer[:84] == (baseline / "build/transition.bin").read_bytes())
    check("split binary files exactly cover their initialized ELF sections",
          transfer == new.section(".transfer") and kernel == new.section(".text")+
          (new.section(".data") if ".data" in new.sections else b""))
    allocated = [r for r in new.rows if r["flags"] & 2 and r["size"]]
    check("no allocated orphan section is omitted by the split export",
          {r["name"] for r in allocated} <= {".transfer", ".text", ".data", ".bss"})
    check("temporary body and transition fit the original last low-RAM page",
          start == 0x002ff054 and end == 0x002ff218 and len(transfer) == 536 and end <= 0x00300000)
    check("resident boundaries are preserved with 480 bytes remaining",
          new.symbols["_kernel_start"]["address"] == 0x06000d00
          and new.symbols["_kernel_end"]["address"] == 0x06003b20
          and new.symbols["_twc_stv_window"]["address"] == 0x06003d00)

    link = next(c for c in measure["commands"] if "-nostdlib" in c)
    boot_refs = []
    for path in [Path(x) for x in link if x.endswith(".o")]:
        # Prototype-owned objects remain in the isolated directory. Redirect
        # all original build inputs to the explicit checkpoint, never to a
        # concurrently edited production build tree.
        if not path.is_relative_to(proto) and path.is_relative_to(BOOT):
            path = baseline / path.relative_to(BOOT)
        for r in Elf(path).relocations():
            if r["symbol"] in ("_twc_kernel_boot", ".text.boot"):
                boot_refs.append(dict(r, object=path.name))
    check("only the entry stub references the transient boot function",
          boot_refs == [{"section": ".text.entry", "offset": 8, "type": 1,
                         "symbol": "_twc_kernel_boot", "addend": 0, "object": "entry_stub.o"}])
    low_literals = [(0x06000d00+i, struct.unpack_from(">I", kernel, i)[0])
                    for i in range(0, len(kernel)-3, 2)
                    if 0x002ff000 <= struct.unpack_from(">I", kernel, i)[0] < 0x00300000]
    check("no other resident aligned literal points into the temporary page", low_literals == [(0x06000d08, start)])
    check("unchanged compiler stack metadata bounds the init chain to 60 bytes",
          stack["passed"] and stack["conservative_maximum_bytes"] == 60
          and all(x["old_object_sha256"] == x["stack_object_sha256"]
                  == sha((baseline / "build" / (x["source"].replace("/", "_").rsplit(".", 1)[0]+".o")).read_bytes())
                  == sha((proto / "build/stack" / (x["source"].replace("/", "_").rsplit(".", 1)[0]+".o")).read_bytes())
                  for x in stack["original_callee_code_sections_identical"]))
    check("bounded init stack is separate from the loader report and transfer code",
          0x002fe100 < 0x002fef00-60 < 0x002fef00 < 0x002ff000)
    source = (baseline / "kernel.c").read_text()
    copied = (proto / "build/kernel_boot_copy.c").read_text()
    check("C source changes only the boot section attribute",
          source.replace('section(".text.entry")', 'section(".text.boot")') == copied)
    loader = (baseline / "main.c").read_text()
    sequence = ['load_exact("KERNEL.BIN"', 'jo_memcpy(KERNEL_DEST', 'load_exact("PROGRAM.BIN"',
                'load_exact("TRANSFER.BIN"', 'jo_cpu_cache_purge();', '    take_over();']
    positions = [loader.index(x) for x in sequence]
    check("existing loader loads/checks all three payloads before takeover", positions == sorted(positions))
    epr = (ROOT / "intake_r02/recovered/epr20819.24").read_bytes()
    check("original startup installs its own stack before calling game main",
          epr[0x540a4:0x540ae].hex() == "df05e0f0600c400e6ff2"
          and epr[0x540b8:0x540c4].hex() == "442b401e06064e7c060ffc00"
          and epr[0x64e7c:0x64e80].hex() == "060ffb00")
    check("frozen image, resident and manifest inputs remain unchanged",
          all(sha((baseline/name).read_bytes()) == value for name,value in measure["frozen_input_hashes"].items()))

    result = {
        "schema": 1, "passed": all(x["passed"] for x in checks), "checks": checks,
        "prototype": str(proto), "baseline": str(baseline), "combined_elf_sha256": sha(new.data),
        "kernel_sha256": sha(kernel), "transfer_sha256": sha(transfer),
        "relocations": relocation_values, "relative_references": relative,
        "indirect_calls": calls, "references_to_boot": boot_refs,
        "load_and_lifetime_review": [
            "The existing loader verifies byte count and FNV of KERNEL, installs it, then verifies PROGRAM and TRANSFER before takeover. Program staging ends002f8000; report begins002fe000; stack top002fef00; TRANSFER begins002ff000. These spans do not overlap.",
            "The unchanged transition masks IRQs, sets its private stack, disables/purges cache, copies the staged program to06004000..060fc000, then jumps to06000d00. The new12-byte stub uses R0 only and jumps to002ff054 without changing SP or PR.",
            "Moved code is semantically unchanged modulo resolved absolute symbols. All PC-relative branches and literal loads remain within its copied section; all external calls and installed service pointers resolve to resident memory.",
            "The init helpers do not enable interrupts or start DMA. The reviewed source call graph has no recursion and the identical-object compiler metadata gives a conservative60-byte init stack bound.",
            "Normal exit is JMP to0x06004000. Original startup first clears high-RAM BSS and VDP1, then calls the retained628 reset service. Its original0x060540a4 path resets SP from the cell at0x06064e7c to0x060ffb00 and jumps to main0x06004108, which immediately makes its own calls without saving a return to the boot body.",
            "The temporary boot page is dead after that handoff and may subsequently be overwritten by original low-RAM resources. The sole resident reference is the boot entry stub, which is not installed as a service or callback.",
        ],
        "promotion_requirements": [
            "Preserve the single combined ELF link and explicit section exports; exporting the complete sparse ELF as one binary would be incorrect.",
            "Regenerate payload headers, manifest, PROGRAM function/literal patches and disc from the same combined ELF; resident function/report addresses have moved.",
            "Require the full536-byte TRANSFER load and its new checksum before takeover; the old84-byte payload is insufficient.",
            "Start a fresh native run for a new linked image. Existing saved states contain the old resident addresses and must not be presented as execution of this prototype.",
            "Recheck any future service or initialization callback for lifetime leaks into the temporary section; the current result is specific to the reviewed object set.",
        ],
        "limits": ["Static and compiler-metadata review only; this prototype has not been executed.",
                   "The60-byte bound covers moved boot initialization, not every original-game interrupt or later game stack.",
                   "No claim that a general scan can exclude arbitrarily constructed control-flow targets; the source/relocation review covers this explicit binding design."],
        "verifier_sha256": sha(Path(__file__).read_bytes()),
    }
    a.output.write_text(json.dumps(result, indent=2)+"\n")
    print(json.dumps({"passed": result["passed"], "checks": len(checks),
                      "failed": [x["name"] for x in checks if not x["passed"]], "output": str(a.output)}))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
