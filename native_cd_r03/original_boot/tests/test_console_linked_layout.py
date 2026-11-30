"""Check the current real SH2 exports against every persistent reservation."""
import copy
import importlib.util
from pathlib import Path
import sys
import unittest

BOOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(BOOT))
SPEC=importlib.util.spec_from_file_location("console_layout_prepare",BOOT/"prepare_payload.py")
PREPARE=importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(PREPARE)


class ConsoleLinkedLayout(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.build=BOOT/"build"
        cls.symbols=PREPARE.elf_symbols(cls.build/"kernel.elf")
        cls.exports={name:(cls.build/(name+".bin")).read_bytes() for name in
                     ("kernel","transition","console_resident","console_aux","console_runtime",
                      "console_fs_init","console_fs_read","console_fs_protected")}

    def verify(self,symbols=None,exports=None):
        e=self.exports if exports is None else exports
        return PREPARE.verify_boot_layout(self.build/"kernel.elf",
            self.symbols if symbols is None else symbols,e["kernel"],e["transition"],True,
            e["console_resident"],e["console_aux"],e["console_runtime"],
            {name:e[name] for name in ("console_fs_init","console_fs_read","console_fs_protected")})

    def test_current_exports_match_their_exact_linked_sections(self):
        report=self.verify()
        self.assertEqual(report["unchanged_transition_prefix_bytes"],84)
        self.assertLessEqual(report["transfer_end"],0x002ff800)
        sections={r["section"]:r for r in report["allocated_exports"]}
        self.assertEqual(sections[".console_fs_protected"]["address"],0x06009770)
        self.assertEqual(sections[".console_fs_protected"]["bytes"],276)
        self.assertTrue(report["cd_scratch_reuses_transfer_after_handoff"])

    def test_changed_export_cannot_be_mixed_with_current_elf(self):
        for name in ("console_runtime","console_fs_init","console_fs_read","console_fs_protected"):
            e=dict(self.exports);e[name]=bytes([e[name][0]^1])+e[name][1:]
            with self.subTest(name=name),self.assertRaisesRegex(ValueError,"bytes differ"):
                self.verify(exports=e)

    def test_scratch_and_fs_boundaries_cannot_expand(self):
        for name in ("_cd_scratch_end","_console_fs_init_end","_console_fs_protected_end"):
            s=copy.deepcopy(self.symbols);s[name]["address"]+=4
            with self.subTest(name=name),self.assertRaises(ValueError):self.verify(symbols=s)


if __name__ == "__main__":unittest.main()
