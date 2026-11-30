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
from console.prepare_console import EXTRA_EXPORTS
EXTRA_NAMES=tuple(name for name,_,_ in EXTRA_EXPORTS)


class ConsoleLinkedLayout(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.build=BOOT/"build"
        cls.symbols=PREPARE.elf_symbols(cls.build/"kernel.elf")
        cls.exports={name:(cls.build/(name+".bin")).read_bytes() for name in
                     ("kernel","transition","console_resident","console_aux","console_runtime",
                      "console_fs_init","console_fs_read","console_fs_protected")+EXTRA_NAMES}

    def verify(self,symbols=None,exports=None):
        e=self.exports if exports is None else exports
        return PREPARE.verify_boot_layout(self.build/"kernel.elf",
            self.symbols if symbols is None else symbols,e["kernel"],e["transition"],True,
            e["console_resident"],e["console_aux"],e["console_runtime"],
            {name:e[name] for name in ("console_fs_init","console_fs_read","console_fs_protected")},
            {name:e[name] for name in EXTRA_NAMES})

    def test_current_exports_match_their_exact_linked_sections(self):
        report=self.verify()
        self.assertEqual(report["unchanged_transition_prefix_bytes"],84)
        self.assertLessEqual(report["transfer_end"],0x002ff800)
        sections={r["section"]:r for r in report["allocated_exports"]}
        self.assertEqual(sections[".console_fs_protected"]["address"],0x06009770)
        self.assertEqual(sections[".console_fs_protected"]["bytes"],276)
        for name,lo,hi in EXTRA_EXPORTS:
            self.assertEqual(sections["."+name]["address"],0x06000000+lo)
            self.assertEqual(sections["."+name]["bytes"],hi-lo)
        self.assertTrue(report["cd_scratch_reuses_transfer_after_handoff"])

    def test_native_filename_helper_is_in_the_installed_statistics_pool(self):
        helper=self.symbols["_name_size"]
        self.assertEqual(helper,{"address":0x06006d7c,"bytes":28})
        self.assertEqual(self.symbols["_console_statistics_pool_b_used_end"]["address"],0x06006d98)
        backup=self.symbols["_native_backup_base_service"]
        self.assertEqual(backup["bytes"],52)
        self.assertGreaterEqual(backup["address"],0x06000d00)
        self.assertLessEqual(backup["address"]+52,self.symbols["_kernel_binary_end"]["address"])
        self.verify()

    def test_loading_wrappers_and_filename_helper_cannot_escape_their_exports(self):
        for name,address in (("_name_size",0x06006d78),
                             ("_name_size",0x06006d80),
                             ("_twc_console_loading_mode",0x002ff054),
                             ("_twc_console_loading_view",0x002f7000)):
            symbols=copy.deepcopy(self.symbols);symbols[name]["address"]=address
            with self.subTest(name=name,address=hex(address)),self.assertRaises(ValueError):
                self.verify(symbols=symbols)

    def test_changed_export_cannot_be_mixed_with_current_elf(self):
        for name in ("console_runtime","console_fs_init","console_fs_read","console_fs_protected")+EXTRA_NAMES:
            e=dict(self.exports);e[name]=bytes([e[name][0]^1])+e[name][1:]
            with self.subTest(name=name),self.assertRaisesRegex(ValueError,"bytes differ"):
                self.verify(exports=e)

    def test_scratch_and_fs_boundaries_cannot_expand(self):
        for name in ("_cd_scratch_end","_console_fs_init_end","_console_fs_protected_end")+tuple("_"+n+"_end" for n in EXTRA_NAMES):
            s=copy.deepcopy(self.symbols);s[name]["address"]+=4
            with self.subTest(name=name),self.assertRaises(ValueError):self.verify(symbols=s)

    def test_missing_extra_export_is_rejected(self):
        e=self.exports
        for omitted in EXTRA_NAMES:
            with self.subTest(omitted=omitted),self.assertRaisesRegex(ValueError,"incomplete"):
                PREPARE.verify_boot_layout(self.build/"kernel.elf",self.symbols,
                    e["kernel"],e["transition"],True,e["console_resident"],
                    e["console_aux"],e["console_runtime"],
                    {name:e[name] for name in ("console_fs_init","console_fs_read","console_fs_protected")},
                    {name:e[name] for name in EXTRA_NAMES if name!=omitted})


if __name__ == "__main__":unittest.main()
