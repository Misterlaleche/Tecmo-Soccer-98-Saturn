"""Static source proof and real-byte execution of the production helper; no emulator claims."""
from copy import deepcopy
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

BOOT=Path(__file__).resolve().parents[1]
REPO=BOOT.parents[1]
spec=importlib.util.spec_from_file_location("audit_audio",BOOT/"console/audit_audio_reuse.py")
audit=importlib.util.module_from_spec(spec);spec.loader.exec_module(audit)


class AudioReuseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.epr=(REPO/"intake_r02/recovered/epr20819.24").read_bytes()
        cls.assets={p.name:p.read_bytes() for p in (REPO/"native_cd_r03/assets/filesystem").glob("SE_*")}
        cls.assets["SG_DRV.DAT"]=(REPO/"native_cd_r03/assets/filesystem/SG_DRV.DAT").read_bytes()
        cls.contract=json.loads((BOOT/"console/contracts/audio_reuse.json").read_text())

    def test_exact_source_and_overlapping_padding(self):
        result=audit.audit_audio_reuse(self.epr,self.assets)
        self.assertTrue(result["passed"])
        self.assertEqual(result["prefix_bytes"],418362)
        self.assertEqual(result["overlapping_bytes"],2)
        self.assertFalse(result["integrated"])

    def test_other_bank_fingerprints_are_distinct(self):
        result=audit.audit_audio_reuse(self.epr,self.assets)
        self.assertEqual(result["fingerprint_be32"],0x008e00b2)
        self.assertEqual(len(result["other_bank_names"]),5)

    def test_changed_audio_reinit_or_source_asset_rejected(self):
        epr=bytearray(self.epr);epr[0x5d474]^=1
        with self.assertRaises(ValueError):audit.audit_audio_reuse(bytes(epr),self.assets)
        assets=dict(self.assets);bank=bytearray(assets["SE_06.BIN"]);bank[0x10000]^=1
        assets["SE_06.BIN"]=bytes(bank)
        with self.assertRaises(ValueError):audit.audit_audio_reuse(self.epr,assets)

    def test_false_tail_or_unsafe_reset_envelope_rejected(self):
        contract=deepcopy(self.contract);contract["bank"]["tail_hex"]="0008"
        with self.assertRaises(ValueError):audit.audit_audio_reuse(self.epr,self.assets,contract)
        contract=deepcopy(self.contract);contract["reset_SH2_RAM_writes"][0]["end"]+=2
        with self.assertRaises(ValueError):audit.audit_audio_reuse(self.epr,self.assets,contract)

    def test_production_helper_real_bytes_and_zero_write_fallback(self):
        compiler=shutil.which("cc")
        if not compiler:self.skipTest("A host C compiler is required")
        with tempfile.TemporaryDirectory(prefix="twc-audio-reuse-") as temporary:
            binary=Path(temporary)/"audio-reuse"
            subprocess.run([compiler,"-std=c99","-O2","-Wall","-Wextra","-Werror",
                            str(BOOT/"console/tests/test_audio_reuse.c"),"-o",str(binary)],check=True)
            result=subprocess.run([str(binary),str(REPO/"native_cd_r03/assets/filesystem/SE_06.BIN")],
                                  text=True,capture_output=True,timeout=15)
            self.assertEqual(result.returncode,0,result.stderr)


if __name__=="__main__":unittest.main()
