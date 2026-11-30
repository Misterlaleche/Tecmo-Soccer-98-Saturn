import copy
import importlib.util
import json
import struct
from pathlib import Path
import unittest

BOOT=Path(__file__).resolve().parents[1]


class StatisticsCave(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        spec=importlib.util.spec_from_file_location('statistics_cave',BOOT/'console/audit_statistics_cave.py')
        cls.audit=importlib.util.module_from_spec(spec);spec.loader.exec_module(cls.audit)
        cls.epr=(BOOT.parents[1]/'intake_r02/recovered/epr20819.24').read_bytes()
        cls.contract=json.loads((BOOT/'console/contracts/statistics_cave.json').read_text())

    def prepared(self):
        program=bytearray(self.epr[0x4000:0xfc000]);program[0x182a:0x1830]=self.audit.NOP;return program

    def test_program_extent_excludes_epr_tail_and_rejects_any_other_size(self):
        program=self.prepared()
        self.assertEqual(len(program),0xf8000)
        self.audit.validate_statistics_install(program,self.epr,bytes(180))
        for changed in (program[:-2],program+bytes(2),program+self.epr[0xfc000:]):
            with self.subTest(size=len(changed)),self.assertRaisesRegex(ValueError,'PROGRAM span'):
                self.audit.validate_statistics_install(changed,self.epr,bytes(180))

    def test_prepared_poll_pointer_requires_the_exact_supplied_symbol(self):
        program=self.prepared();struct.pack_into('>I',program,0x2c50,0x06008e8c)
        self.audit.validate_statistics_install(program,self.epr,bytes(180),poll_address=0x06008e8c)
        for symbol in (None,0x06008e8e,0x06008a9e,0x06009480,0x06008e8d):
            with self.subTest(symbol=symbol),self.assertRaises(ValueError):
                self.audit.validate_statistics_install(program,self.epr,bytes(180),poll_address=symbol)

    def test_exact_182_bytes_leave_next_function_and_shared_literals_live(self):
        report=self.audit.audit_statistics_cave(self.epr)
        self.assertEqual(report['raw_span'],[0x6c64,0x6d1a]);self.assertEqual(report['total_bytes'],182)
        self.assertEqual(report['upper_clone_pointers_retired_by_BSS'],5)
        self.assertEqual(report['external_literal_halves_classified'],[0x6af2,0x6c56])
        program=self.prepared();before=bytes(program)
        installed=self.audit.validate_statistics_install(program,self.epr,bytes(182))
        self.assertTrue(installed['retained_neighbors_unchanged']);self.assertEqual(bytes(program),before)

    def test_original_or_partial_callsite_cannot_install(self):
        for patch in (self.epr[0x582a:0x5830],bytes.fromhex('0009430b0009')):
            program=self.prepared();program[0x182a:0x1830]=patch
            with self.assertRaisesRegex(ValueError,'NOP'):
                self.audit.validate_statistics_install(program,self.epr,bytes(180))

    def test_size_or_odd_extent_cannot_overwrite_neighbor(self):
        for size in (0,181,184):
            with self.subTest(size=size),self.assertRaisesRegex(ValueError,'span'):
                self.audit.validate_statistics_install(self.prepared(),self.epr,bytes(size))

    def test_live_neighbors_and_shared_literals_cannot_change(self):
        for at in (0x5a48,0x6c2c,0x6c54,0x6d1a,0x6d6e,0x6d98):
            program=self.prepared();program[at-0x4000]^=1
            with self.subTest(at=hex(at)),self.assertRaisesRegex(ValueError,'neighbor'):
                self.audit.validate_statistics_install(program,self.epr,bytes(180))

    def test_incomplete_contract_or_expanded_reservation_is_rejected(self):
        for key in ('guards','instruction_references','pointer_references'):
            contract=copy.deepcopy(self.contract);contract[key].pop()
            with self.subTest(key=key),self.assertRaises(ValueError):
                self.audit.audit_statistics_cave(self.epr,contract)
        contract=copy.deepcopy(self.contract);contract['raw_span'][1]+=2
        with self.assertRaisesRegex(ValueError,'reservation'):
            self.audit.audit_statistics_cave(self.epr,contract)

    def test_wrong_source_and_already_changed_body_are_rejected(self):
        original=bytearray(self.epr);original[0x582a]^=1
        with self.assertRaises(ValueError):self.audit.audit_statistics_cave(bytes(original))
        program=self.prepared();program[0x2c64]^=1
        with self.assertRaisesRegex(ValueError,'already changed'):
            self.audit.validate_statistics_install(program,self.epr,bytes(180))


if __name__=='__main__': unittest.main()
