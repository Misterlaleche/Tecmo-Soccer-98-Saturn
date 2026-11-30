"""Console patches must be bounded, attributable and guarded by the exact source."""
import importlib.util
import copy
import json
from pathlib import Path
import struct
import sys
import unittest

BOOT = Path(__file__).resolve().parents[1]
ROOT = BOOT.parents[1]
sys.path.insert(0, str(BOOT))
SPEC = importlib.util.spec_from_file_location("prepare_console", BOOT / "console/prepare_console.py")
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class ConsolePayload(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.epr = (ROOT / "intake_r02/recovered/epr20819.24").read_bytes()
        cls.symbols = {"_twc_console_poll": {"address": 0x06008e8c},
                       "_twc_console_dispatch": {"address": 0x06008af4},
                       "_twc_crt_vdp1_hook": {"address": 0x060093c0},
                       "_twc_crt_window1_clip": {"address": 0x06009420},
                       "_twc_crt_window1_local": {"address": 0x06009440},
                       "_twc_console_scheduler": {"address": 0x06002000},
                       "_twc_console_join_poll": {"address": 0x002f6648},
                       "_twc_console_loading_mode": {"address": 0x002f664c},
                       "_twc_console_loading_view": {"address": 0x002f6650},
                       "_console_runtime_start": {"address": 0x002f6648},
                       "_console_runtime_binary_end": {"address": 0x002f6658}}
        cls.fs_exports = {}
        for name, lo, hi in (("console_fs_init",0x9620,0x96bc),
                             ("console_fs_read",0x96c8,0x9764),
                             ("console_fs_protected",0x9770,0x9884)):
            cls.fs_exports[name] = bytes.fromhex("0009") * ((hi-lo)//2)
            for suffix, value in (("start",lo),("used_end",hi),("end",hi)):
                cls.symbols["_"+name+"_"+suffix] = {"address":0x06000000+value}
        cls.extra_exports = {}
        for name, lo, hi in (("console_statistics",0x6c64,0x6d1a),
                             ("console_credit_data",0x64930,0x649a4),
                             ("console_fs_error",0x649ac,0x649bc),
                             ("console_acct_tail",0x9ad4,0x9aec),
                             ("console_capa_tail",0x9af8,0x9b10),
                             ("console_table_pool",0x9b2c,0x9b48),
                             ("console_statistics_pool_b",0x6d7c,0x6d98)):
            cls.extra_exports[name] = bytes.fromhex("0009")*((hi-lo)//2)
            for suffix,value in (("start",lo),("used_end",hi),("end",hi)):
                cls.symbols["_"+name+"_"+suffix] = {"address":0x06000000+value}
        for name, at in (("_twc_fs_init",0x06001000),("_twc_fs_read",0x06001100),
                         ("_twc_fs_read_protected",0x06001200),
                         ("_twc_load_acct_table",0x06001300),("_twc_load_capa_table",0x06001400)):
            cls.symbols[name] = {"address":at}
        cls.runtime = bytes.fromhex("0009") * 8
        cls.resident = bytes.fromhex("000b0009") + bytes(1600)
        cls.auxiliary = bytes.fromhex("0009") + bytes(240) + bytes.fromhex("06003d3c06003d4406004a6c") + bytes(4)
        cls.flow = json.loads((BOOT / "console/contracts/flow.json").read_text())
        cls.attract = json.loads((BOOT / "console/contracts/attract.json").read_text())

    def prepared_program(self, epr=None):
        epr = self.epr if epr is None else epr
        program = bytearray(epr[0x4000:0xfc000])
        for offset in (0x8b50,0x8b54,0x8b60,0x8b6c):
            struct.pack_into(">I",program,offset-0x4000,struct.unpack_from(">I",epr,offset)[0]+0x3700)
        for at, name in ((0x9614,"_twc_fs_init"),(0x96bc,"_twc_fs_read"),
                         (0x9764,"_twc_fs_read_protected"),
                         (0x9ac8,"_twc_load_acct_table"),(0x9aec,"_twc_load_capa_table")):
            program[at-0x4000:at+12-0x4000] = (bytes.fromhex("d001402b00090009")
                                                +struct.pack(">I",self.symbols[name]["address"]))
        return program

    def patch(self, epr=None, program=None, resident=None, runtime=None, fs_exports=None, extra_exports=None):
        epr = self.epr if epr is None else epr
        if program is None:
            program = self.prepared_program(epr)
        return MODULE.patch_console(program, epr, self.symbols,
            self.resident if resident is None else resident,self.auxiliary,
            self.runtime if runtime is None else runtime,
            self.fs_exports if fs_exports is None else fs_exports,
            self.extra_exports if extra_exports is None else extra_exports)

    def test_complete_patch_does_not_cross_audited_extents(self):
        original = self.prepared_program()
        output, changes = self.patch()
        covered = set()
        for row in changes:
            at = row["payload_offset"]
            after = bytes.fromhex(row["replacement_hex"])
            cells = set(range(at, at + len(after)))
            self.assertFalse(cells & covered)
            covered |= cells
            self.assertEqual(output[at:at+len(after)], after)
        for i, (a, b) in enumerate(zip(original, output)):
            if a != b:
                self.assertIn(i, covered)
        self.assertEqual(len(output), len(original))
        self.assertEqual(output[0x94cc-0x4000:0x94dc-0x4000], self.epr[0x94cc:0x94dc])

    def test_credit_tail_calls_keep_their_delay_slot_and_reach_one_rts(self):
        output, _ = self.patch()
        for row in self.flow["credit_cave"]["callers"]:
            address = int(row["source"], 16)
            if 0x06008a9e <= address < 0x06008ba0:
                continue
            at = address - 0x06004000
            opcode = struct.unpack_from(">H", output, at)[0]
            disp = opcode & 4095
            if disp & 2048:
                disp -= 4096
            self.assertEqual(address + 4 + disp*2, 0x06008e88)
            self.assertEqual(opcode >> 12, 0xb if row["kind"] == "BSR" else 0xa)
            self.assertEqual(output[at+2:at+4], self.epr[address-0x06000000+2:address-0x06000000+4])

    def test_title_still_has_press_start_and_all_poll_routes_use_console_gateway(self):
        output, _ = self.patch()
        for literal in self.flow["idle_poll"]["pointer_literals"]:
            self.assertEqual(struct.unpack_from(">I", output, int(literal,16)-0x06004000)[0],
                             self.symbols["_twc_console_poll"]["address"])
        self.assertEqual(output[0x648f8-0x4000:0x64907-0x4000], b"P1 Press Start\0")
        self.assertEqual(output[0x64907-0x4000], 255)
        self.assertEqual(output[0x64908-0x4000:0x6491c-0x4000], b"P2 Press Start" + bytes(6))
        self.assertEqual(output[0x6491c-0x4000:0x6492f-0x4000], b"PRESS START BUTTON\0")

    def test_scheduler_and_join_hooks_replace_only_pointer_cells(self):
        output, _ = self.patch()
        for at, target in ((0x4228, 0x06002000), (0x68c8, 0x002f6648)):
            self.assertEqual(struct.unpack_from(">I", output, at-0x4000)[0], target)
            self.assertEqual(output[at+4-0x4000:at+12-0x4000], self.epr[at+4:at+12])

    def test_loading_scope_replaces_only_the_five_audited_pointer_cells(self):
        output, changes = self.patch()
        expected = [(at, "_twc_console_loading_mode")
                    for at in (0x6d78,0x8068,0x82c8,0x84f0)]
        expected.append((0x890c,"_twc_console_loading_view"))
        rows = [row for row in changes if row["kind"] == "console_loading_scope_pointer"]
        self.assertEqual([(row["raw_offset"],row["replacement_symbol"]) for row in rows], expected)
        for at, name in expected:
            self.assertEqual(struct.unpack_from(">I",output,at-0x4000)[0],self.symbols[name]["address"])
            self.assertEqual(output[at-0x4000-4:at-0x4000],self.epr[at-4:at])
        self.assertEqual(output[0x582a-0x4000:0x5830-0x4000],bytes.fromhex("000900090009"))

    def test_loading_pointer_preimages_are_required_in_prepared_program(self):
        for at in (0x6d78,0x8068,0x82c8,0x84f0,0x890c):
            prepared = self.prepared_program()
            prepared[at-0x4000] ^= 1
            with self.subTest(at=hex(at)),self.assertRaises(ValueError):
                self.patch(program=prepared)

    def test_loading_wrappers_must_target_installed_runtime_code(self):
        for name in ("_twc_console_loading_mode","_twc_console_loading_view"):
            for target in (0x002f6647,0x002f6649,0x002f6658,0x002ff054):
                symbols = copy.deepcopy(self.symbols)
                symbols[name]["address"] = target
                with self.subTest(name=name,target=hex(target)),self.assertRaises(ValueError):
                    MODULE.patch_console(self.prepared_program(),self.epr,symbols,
                        self.resident,self.auxiliary,self.runtime,self.fs_exports,self.extra_exports)

    def test_runtime_uses_exact_ff_carrier_without_altering_table_data(self):
        output, changes = self.patch()
        self.assertEqual(output[0xfa000-0x4000:0xfa010-0x4000], self.runtime)
        self.assertEqual(output[0xfa010-0x4000:0xfa9b8-0x4000], bytes([255])*(0x9b8-16))
        self.assertEqual(output[0xa0000-0x4000:0xd8000-0x4000], self.epr[0xa0000:0xd8000])
        carrier = [r for r in changes if r["kind"] == "console_runtime_carrier"]
        self.assertEqual(len(carrier), 1)
        self.assertEqual(carrier[0]["runtime_destination"], 0x002f6648)

    def test_fs_tail_exports_preserve_the_next_live_function(self):
        output, changes = self.patch()
        tails = [r for r in changes if r["kind"] == "console_retired_fs_tail"]
        self.assertEqual([(r["raw_offset"], r["bytes"]) for r in tails],
                         [(0x9620, 156), (0x96c8, 156), (0x9770, 276)])
        prepared = self.prepared_program()
        for at in (0x9614,0x96bc,0x9764):
            self.assertEqual(output[at-0x4000:at+12-0x4000], prepared[at-0x4000:at+12-0x4000])
        self.assertEqual(output[0x9884-0x4000:0x98a2-0x4000], self.epr[0x9884:0x98a2])

    def test_original_fs_entries_must_be_disabled_before_their_tails_are_used(self):
        program = bytearray(self.epr[0x4000:0xfc000])
        for at in (0x8b50,0x8b54,0x8b60,0x8b6c):
            struct.pack_into(">I",program,at-0x4000,struct.unpack_from(">I",self.epr,at)[0]+0x3700)
        with self.assertRaisesRegex(ValueError, "FS entr"):
            self.patch(program=program)

    def test_incomplete_or_oversized_fs_exports_are_rejected(self):
        exports = dict(self.fs_exports)
        exports.pop("console_fs_read")
        with self.assertRaisesRegex(ValueError, "FS exports"):
            self.patch(fs_exports=exports)
        exports = dict(self.fs_exports)
        exports["console_fs_protected"] += b"\0\0"
        with self.assertRaisesRegex(ValueError, "FS export"):
            self.patch(fs_exports=exports)

    def test_retired_extra_caves_keep_their_original_neighbors(self):
        output, changes = self.patch()
        spans = [(0x6c64,0x6d1a),(0x64930,0x649a4),(0x649ac,0x649bc),
                 (0x9ad4,0x9aec),(0x9af8,0x9b10),(0x9b2c,0x9b48),(0x6d7c,0x6d98)]
        rows = [r for r in changes if r["kind"] == "console_retired_extra_span"]
        self.assertEqual([(r["raw_offset"],r["bytes"]) for r in rows],[(lo,hi-lo) for lo,hi in spans])
        prepared = self.prepared_program()
        for lo,hi in spans:
            with self.subTest(span=(lo,hi)):
                before = (struct.pack(">I",self.symbols["_twc_console_loading_mode"]["address"])
                          if lo == 0x6d7c else prepared[lo-0x4000-4:lo-0x4000])
                self.assertEqual(output[lo-0x4000-4:lo-0x4000],before)
                self.assertEqual(output[hi-0x4000:hi-0x4000+4],prepared[hi-0x4000:hi-0x4000+4])

    def test_active_original_table_loader_blocks_auxiliary_installation(self):
        prepared=self.prepared_program()
        prepared[0x9ac8-0x4000:0x9ad4-0x4000]=self.epr[0x9ac8:0x9ad4]
        with self.assertRaisesRegex(ValueError,"original entry"):
            self.patch(program=prepared)

    def test_oversized_unaligned_or_already_used_carrier_is_rejected(self):
        for runtime in (b"", self.runtime[:-1], bytes(0x9bc)):
            with self.subTest(size=len(runtime)), self.assertRaises(ValueError):
                self.patch(runtime=runtime)
        program = self.prepared_program()
        program[0xfa000-0x4000] = 0
        with self.assertRaises(ValueError):
            self.patch(program=program)

    def test_only_classified_card_waits_are_extended(self):
        output, changes = self.patch()
        waits = [r for r in changes if r["kind"] == "console_attract_text_wait"]
        self.assertEqual(len(waits), 112)
        for row in self.attract["entries"]:
            at = row["epr_offset"]-0x4000
            self.assertEqual(output[at:at+2].hex(), row["replacement"])
            self.assertEqual(row["new_scheduler_periods"]-row["fade_in_period_budget"],180)

    def test_vs_hold_is_shortened_without_altering_intro_or_skip_poll(self):
        output, changes = self.patch()
        self.assertEqual(output[0x877c-0x4000:0x877e-0x4000], bytes.fromhex("003c"))
        self.assertEqual(output[0x86b8-0x4000:0x86d4-0x4000], self.epr[0x86b8:0x86d4])
        self.assertEqual(output[0x8958-0x4000:0x8a00-0x4000], self.epr[0x8958:0x8a00])
        holds = [r for r in changes if r["kind"] == "console_vs_hold"]
        self.assertEqual(len(holds), 1)
        self.assertEqual(holds[0]["original_periods"], 210)
        self.assertEqual(holds[0]["periods"], 60)

    def test_shared_literals_are_preserved_at_the_new_pc_relative_destinations(self):
        output,_ = self.patch()
        for instruction,literal,value in ((0x8a5c,0x8b90,0x06003d3c),
                (0x8a6c,0x8b94,0x06003d44),(0x8a84,0x8b94,0x06003d44),
                (0x8a94,0x8b98,0x06004a6c)):
            opcode = struct.unpack_from(">H",output,instruction-0x4000)[0]
            self.assertEqual(((instruction+4)&~3)+4*(opcode&255),literal)
            self.assertEqual(struct.unpack_from(">I",output,literal-0x4000)[0],value)

    def test_crt_hook_literal_is_aligned_and_original_system_clip_is_retained(self):
        output,_ = self.patch()
        opcode = struct.unpack_from(">H",output,0x64342-0x4000)[0]
        literal = ((0x64342+4)&~3)+4*(opcode&255)
        self.assertEqual(literal,0x6434c)
        self.assertEqual(struct.unpack_from(">I",output,literal-0x4000)[0],
                         self.symbols["_twc_crt_vdp1_hook"]["address"])
        self.assertEqual(output[0x64300-0x4000:0x64342-0x4000],self.epr[0x64300:0x64342])

    def test_wrong_epr_and_already_patched_spans_are_rejected(self):
        epr = bytearray(self.epr)
        epr[0x648f8] ^= 1
        with self.assertRaises(ValueError):
            self.patch(epr=bytes(epr))
        program = bytearray(self.epr[0x4000:0xfc000])
        program[0x5884-0x4000] ^= 1
        with self.assertRaises(ValueError):
            self.patch(program=bytes(program))

    def test_bad_cave_size_and_missing_rts_are_rejected(self):
        for data in (self.resident[:-1], bytes(1604), self.resident+bytes(4)):
            with self.subTest(size=len(data)), self.assertRaises(ValueError):
                self.patch(resident=data)


if __name__ == "__main__":
    unittest.main()
