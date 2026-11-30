"""Master actual ISO9660 fixtures through Jo's adapter, then read the directory and bytes."""
import copy
import hashlib
import io
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import unittest

CD = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(CD/'python_deps'))
import pycdlib

CODEC = runpy.run_path(str(CD.parent/'native_cd_r03/original_boot/console/pack_assets.py'))


class PackedIso(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.assets = self.root/'cd'
        self.assets.mkdir()
        (self.assets/'0.BIN').write_bytes(b'start')
        self.ip = self.root/'ip.bin'
        self.ip.write_bytes(b'SEGA SEGASATURN fixture')
        self.iso = self.root/'fixture.iso'
        self.catalog = {'format': 'TWZ1/TWZ2', 'assets': []}
        for i in range(234):
            name = ('TECMO.DAT', 'MOTION.DAT')[i] if i < 2 else f'F{i:03}.DAT'
            logical = bytes([i])*1024 if i < 2 else bytes([i])
            packed = CODEC['pack'](logical, motion=i == 1) if i < 2 else logical
            (self.assets/name).write_bytes(packed)
            self.catalog['assets'].append(dict(name=name, encoded=i < 2, iso_version=2 if i < 2 else 1,
                encoding=('TWZ1', 'TWZ2')[i] if i < 2 else 'raw',
                stored_bytes=len(packed), stored_sha256=hashlib.sha256(packed).hexdigest(),
                original_bytes=len(logical), original_sha256=hashlib.sha256(logical).hexdigest(),
                original_fnv1a32=f'{CODEC["fnv"](logical):08x}'))

    def master(self, catalog):
        manifest = self.root/'packed_assets.json'
        manifest.write_text(json.dumps(catalog))
        return subprocess.run([sys.executable, CD/'bin/mkisofs', '-generic-boot', self.ip,
                               '-o', self.iso, self.assets], capture_output=True, text=True,
                              env={**os.environ, 'TWC_PACKED_ASSETS': str(manifest)})

    def verify_iso(self, catalog):
        result = self.master(catalog)
        self.assertEqual(result.returncode, 0, result.stderr)
        metadata = json.loads(self.iso.with_suffix('.iso.meta.json').read_text())
        self.assertEqual(metadata['asset_encoding']['format'], catalog['format'])
        reader = pycdlib.PyCdlib()
        reader.open(str(self.iso))
        self.addCleanup(reader.close)
        names = {r.file_identifier().decode() for r in reader.list_children(iso_path='/') if not r.is_dir()}
        self.assertEqual(len(names), 235)
        for item in catalog['assets']:
            identifier = f'{item["name"]};{item["iso_version"]}'
            self.assertIn(identifier, names)
            file = io.BytesIO()
            reader.get_file_from_iso_fp(file, iso_path='/'+identifier)
            self.assertEqual(file.getvalue(), (self.assets/item['name']).read_bytes())

    def test_mixed_assets_use_both_footers_and_iso_version_two(self):
        self.verify_iso(self.catalog)

    def test_legacy_manifest_infers_twz1_and_raw(self):
        self.catalog['format'] = 'TWZ1'
        row = self.catalog['assets'][1]
        stored = CODEC['pack'](bytes([1])*1024)
        (self.assets/row['name']).write_bytes(stored)
        row.update(stored_bytes=len(stored), stored_sha256=hashlib.sha256(stored).hexdigest())
        for row in self.catalog['assets']:
            del row['encoding']
        self.verify_iso(self.catalog)

    def test_rejects_disagreement_in_format_logical_identity_or_raw_content(self):
        cases = [(1, 'encoding', 'TWZ1'), (0, 'encoding', 'TWZ2'), (1, 'encoding', None),
                 (1, 'original_bytes', 1026), (0, 'original_fnv1a32', 'fe001111'),
                 (1, 'iso_version', 1), (2, 'encoding', 'TWZ1'),
                 (2, 'original_bytes', 5), (2, 'original_sha256', '0'*64)]
        for idx, key, value in cases:
            with self.subTest(idx=idx, key=key, value=value):
                bad = copy.deepcopy(self.catalog)
                if value is None:
                    del bad['assets'][idx][key]
                else:
                    bad['assets'][idx][key] = value
                self.assertNotEqual(self.master(bad).returncode, 0)
                self.assertFalse(self.iso.exists())
        self.catalog['format'] = 'TWZ1'
        self.assertNotEqual(self.master(self.catalog).returncode, 0)


if __name__ == '__main__':
    unittest.main()
