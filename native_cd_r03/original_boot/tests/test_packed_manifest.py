"""Stored CD identities must remain distinct from decoded resource identities."""
import hashlib
import importlib.util
import json
import runpy
from pathlib import Path
import tempfile
import unittest

BOOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("build_original_packed", BOOT / "build_original.py")
BUILD = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(BUILD)
CODEC = runpy.run_path(str(BOOT / "console/pack_assets.py"))


def sha(data):
    return hashlib.sha256(data).hexdigest()


class PackedManifest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="twc-packed-manifest-")
        self.addCleanup(self.temp.cleanup)
        self.project = Path(self.temp.name)
        (self.project / "build").mkdir()
        (self.project / "cd").mkdir()
        resources, packed = [], []
        for i in range(234):
            name = f"F{i:03}.DAT"
            logical = bytes([i])*(128 if i == 0 else 32)
            stored = CODEC["pack"](logical) if i == 0 else logical
            resources.append({"name":name,"bytes":len(logical),"sha256":sha(logical),"treatment":"raw"})
            packed.append({"name":name,"original_bytes":len(logical),"stored_bytes":len(stored),
                           "original_sha256":sha(logical),"stored_sha256":sha(stored),
                           "original_fnv1a32":f'{CODEC["fnv"](logical):08x}',"encoded":i==0,"iso_version":2 if i==0 else 1})
            (self.project / "cd" / name).write_bytes(stored)
        self.manifest = self.project / "payload_manifest.json"
        self.manifest.write_text(json.dumps({"resources":resources,"resource_count":234}))
        self.packed_path = self.project / "build/packed_assets.json"
        self.packed_path.write_text(json.dumps({"format":"TWZ1","assets":packed,"encoded_count":1,
                                              "round_trip_verified":True}))
        self.original = self.manifest.read_bytes()

    def apply(self):
        self.assertTrue(hasattr(BUILD,"record_packed_assets"),
                        "Packed CD preparation must publish exact stored and logical identities")
        BUILD.record_packed_assets(self.project)

    def test_stored_and_logical_identities_are_separate(self):
        self.apply()
        report = json.loads(self.manifest.read_text())
        packed, raw = report["resources"][:2]
        self.assertEqual((packed["bytes"],packed["logical_bytes"],packed["iso_version"]),(len(CODEC["pack"](bytes(128))),128,2))
        self.assertNotEqual(packed["sha256"],packed["logical_sha256"])
        self.assertEqual((raw["bytes"],raw["logical_bytes"],raw["iso_version"]),(32,32,1))
        self.assertEqual(raw["sha256"],raw["logical_sha256"])
        self.assertEqual(report["packed_assets"]["manifest_sha256"],sha(self.packed_path.read_bytes()))
        self.assertTrue(report["console_cd_compression_enabled"])

    def test_mixed_format_reports_the_real_container_and_checks_its_footer(self):
        catalog = json.loads(self.packed_path.read_text())
        catalog["format"] = "TWZ1/TWZ2"
        for row in catalog["assets"]:
            row["encoding"] = "raw"
        row = catalog["assets"][0]
        row["encoding"] = "TWZ2"
        self.packed_path.write_text(json.dumps(catalog))
        with self.assertRaisesRegex(ValueError, "footer"):
            self.apply()
        self.assertEqual(self.manifest.read_bytes(), self.original)
        path = self.project / "cd" / row["name"]
        data = CODEC["pack"](bytes(128), motion=True)
        path.write_bytes(data)
        row["stored_sha256"] = sha(data)
        self.packed_path.write_text(json.dumps(catalog))
        self.apply()
        report = json.loads(self.manifest.read_text())
        self.assertEqual(report["resources"][0]["encoding"], "TWZ2")
        self.assertEqual(report["packed_assets"]["format"], "TWZ1/TWZ2")
        self.assertEqual(report["resources"][0]["iso_version"], 2)

    def test_wrong_stored_file_aborts_without_rewriting_manifest(self):
        (self.project / "cd/F000.DAT").write_bytes(b"wrong")
        with self.assertRaisesRegex(ValueError,"stored|Stored"):
            self.apply()
        self.assertEqual(self.manifest.read_bytes(),self.original)

    def test_missing_entry_or_wrong_logical_identity_is_rejected(self):
        packed = json.loads(self.packed_path.read_text())
        packed["assets"].pop()
        self.packed_path.write_text(json.dumps(packed))
        with self.assertRaisesRegex(ValueError,"inventory"):
            self.apply()
        self.assertEqual(self.manifest.read_bytes(),self.original)
        packed["assets"].append({"name":"F233.DAT"})
        packed["assets"][0]["original_sha256"] = "0"*64
        self.packed_path.write_text(json.dumps(packed))
        with self.assertRaisesRegex(ValueError,"logical|Logical"):
            self.apply()
        self.assertEqual(self.manifest.read_bytes(),self.original)


if __name__ == "__main__":
    unittest.main()
