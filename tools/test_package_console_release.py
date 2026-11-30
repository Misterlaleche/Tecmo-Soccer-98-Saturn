"""Release provenance behavior, using a tiny real Git repository and ZIP."""
from pathlib import Path
import contextlib
import hashlib
import importlib.util
import io
import json
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile


SCRIPT = Path(__file__).with_name('package_console_release.py')
SPEC = importlib.util.spec_from_file_location('release_subject', SCRIPT)
SUBJECT = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(SUBJECT)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class ReleaseIdentity(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.repo = self.root / 'repo'
        self.repo.mkdir()
        (self.repo / 'tools').mkdir()
        (self.repo / 'unit.c').write_text('int fixture(void) { return 1; }\n')
        subprocess.run(['git', 'init', '-q'], cwd=self.repo, check=True)
        subprocess.run(['git', 'add', 'unit.c'], cwd=self.repo, check=True)
        subprocess.run(['git', '-c', 'user.name=Release Test', '-c',
                        'user.email=release-test@example.invalid', 'commit',
                        '-qm', 'fixture'], cwd=self.repo, check=True)
        self.freeze = self.root / 'freeze'
        self.freeze.mkdir()
        (self.freeze / 'source_snapshot').mkdir()
        (self.freeze / 'game.bin').write_bytes(b'candidate M fixture\n')
        (self.freeze / 'game.cue').write_text('FILE "game.bin" BINARY\n')
        (self.freeze / 'payload_manifest.json').write_text('{"fixture":true}\n')
        (self.freeze / 'source_snapshot/unit.c').write_bytes((self.repo / 'unit.c').read_bytes())
        names = ['game.bin', 'game.cue', 'payload_manifest.json', 'source_snapshot/unit.c']
        rows = [dict(path=n, bytes=(self.freeze / n).stat().st_size,
                     sha256=sha(self.freeze / n)) for n in names]
        (self.freeze / 'freeze_manifest.json').write_text(json.dumps(
            dict(static_passed=True, runtime_eligible=True, files=rows)))
        self.evidence = self.root / 'evidence'
        self.evidence.mkdir()
        self.audit = dict(status='pass', freeze=dict(status='pass',
            bin_sha256=sha(self.freeze / 'game.bin'),
            manifest_sha256=sha(self.freeze / 'payload_manifest.json'),
            inventory_sha256=sha(self.freeze / 'freeze_manifest.json')),
            runs=[dict(run='m_cold', status='pass', endpoint='native game',
                       game_continuity_claimed=False),
                  dict(run='m_menu', status='pass', endpoint='native game',
                       game_continuity_claimed=True),
                  dict(run='m_bios', status='pass', endpoint='BIOS terminal',
                       game_continuity_claimed=False)])
        self.acceptance = dict(passed=True, physical_saturn_tested=False,
            bin_sha256=sha(self.freeze / 'game.bin'),
            required_runs=['m_cold', 'm_menu', 'm_bios'])
        # A baseline from another candidate is legitimate comparison evidence.
        (self.evidence / 'historical_k.json').write_text(json.dumps(
            dict(bin_sha256='b' * 64, role='historical comparison')))
        self.index = dict(root=str(self.evidence), files=[])
        self.refresh_audit()
        self.readme = self.root / 'README.md'
        self.readme.write_text('Synthetic test only; not a release.\n')
        self.output = self.root / 'release.zip'

    def refresh_audit(self):
        path = self.evidence / 'identity.json'
        path.write_text(json.dumps(self.audit))
        self.acceptance['identity_audit'] = dict(path='identity.json', sha256=sha(path))
        self.index['files'] = [dict(path='identity.json', sha256=sha(path)),
            dict(path='historical_k.json', sha256=sha(self.evidence / 'historical_k.json'),
                 role='historical comparison')]

    def set_target(self, target):
        payload = self.freeze / 'payload_manifest.json'
        payload.write_text(json.dumps(dict(target=target, saroo_enabled=target == 'SAROO')))
        inventory = json.loads((self.freeze / 'freeze_manifest.json').read_text())
        row = next(row for row in inventory['files'] if row['path'] == 'payload_manifest.json')
        row.update(bytes=payload.stat().st_size, sha256=sha(payload))
        (self.freeze / 'freeze_manifest.json').write_text(json.dumps(inventory))
        self.audit['freeze'].update(manifest_sha256=sha(payload),
            inventory_sha256=sha(self.freeze / 'freeze_manifest.json'))
        self.refresh_audit()

    def package(self, *options):
        acceptance = self.root / 'acceptance.json'
        acceptance.write_text(json.dumps(self.acceptance))
        index = self.root / 'index.json'
        index.write_text(json.dumps(self.index))
        argv = [str(SCRIPT), '--freeze', str(self.freeze), '--acceptance', str(acceptance),
                '--source-ref', 'HEAD', '--readme', str(self.readme), '--evidence-index',
                str(index), '--output', str(self.output), *options]
        stdout = io.StringIO()
        # Only locate the tiny fixture repo; Git, hashes, source matching and ZIP
        # writes are the real production path.
        with patch.object(sys, 'argv', argv), patch.object(SUBJECT, '__file__',
                str(self.repo / 'tools/package_console_release.py')), contextlib.redirect_stdout(stdout):
            try:
                SUBJECT.main()
            except SystemExit as error:
                self.fail('The requested distribution must be handled before export: ' + str(error))
        return json.loads(stdout.getvalue())

    def add_generated_header(self, snapshot=None, artifact=None):
        name = 'native_cd_r03/original_boot/payload_generated.h'
        header = ('/* Generated: exact payload identities and disjoint runtime layout. */\n'
                  '#define TWC_PROGRAM_BYTES 4u\n#define TWC_PROGRAM_FNV 0x00000001u\n'
                  '#define TWC_KERNEL_BYTES 8u\n#define TWC_KERNEL_FNV 0x00000002u\n'
                  '#define TWC_TRANSITION_BYTES 12u\n#define TWC_TRANSITION_FNV 0x00000003u\n'
                  '#define TWC_KERNEL_END 0x06001234u\n')
        payload = self.freeze / 'payload_manifest.json'
        payload.write_text(json.dumps(dict(copied_bytes=4, program_fnv1a32='00000001',
            kernel_image_bytes=8, kernel_fnv1a32='00000002', transition_bytes=12,
            transition_fnv1a32='00000003', kernel_symbols={'_kernel_end': {'address': 0x06001234}})))
        frozen_header = self.freeze / ('source_snapshot/' + name)
        frozen_header.parent.mkdir(parents=True)
        frozen_header.write_text(header if snapshot is None else snapshot)
        (self.freeze / 'payload_generated.h').write_text(header if artifact is None else artifact)
        # The published default header belongs to a later target build. It is
        # regenerated before compiling main.c; ordinary source must still match.
        published = self.repo / name
        published.parent.mkdir(parents=True)
        published.write_text('/* generated for another target */\n')
        subprocess.run(['git', 'add', name], cwd=self.repo, check=True)
        subprocess.run(['git', '-c', 'user.name=Release Test', '-c',
                        'user.email=release-test@example.invalid', 'commit', '-qm',
                        'second target generated header'], cwd=self.repo, check=True)
        self.refresh_frozen_inputs(['payload_manifest.json', 'payload_generated.h',
                                    'source_snapshot/' + name])

    def refresh_frozen_inputs(self, names):
        inventory_path = self.freeze / 'freeze_manifest.json'
        inventory = json.loads(inventory_path.read_text())
        for name in names:
            inventory['files'] = [r for r in inventory['files'] if r['path'] != name]
            path = self.freeze / name
            if path.is_file():
                inventory['files'].append(dict(path=name, bytes=path.stat().st_size, sha256=sha(path)))
        inventory_path.write_text(json.dumps(inventory))
        self.audit['freeze'].update(manifest_sha256=sha(self.freeze / 'payload_manifest.json'),
                                    inventory_sha256=sha(inventory_path))
        self.refresh_audit()

    def add_boot_transport(self):
        self.add_generated_header()
        # One literal A and a length-18 copy at distance 1.
        raw = b'A' * 19
        packed = b'JOLZ' + bytes.fromhex('000000138041000f')
        (self.freeze / 'cd').mkdir()
        (self.freeze / 'cd/PROGRAM.BIN').write_bytes(raw)
        (self.freeze / 'cd/BOOTPG.BIN').write_bytes(packed)
        self.header_names = ['payload_generated.h',
                             'source_snapshot/native_cd_r03/original_boot/payload_generated.h']
        for name in self.header_names:
            header = self.freeze / name
            text = header.read_text().replace('PROGRAM_BYTES 4u', 'PROGRAM_BYTES 19u')
            text = text.replace('PROGRAM_FNV 0x00000001u', 'PROGRAM_FNV 0xcc069872u')
            header.write_text(text + '#define TWC_BOOT_PROGRAM_JOLZ 1\n')
        payload = self.freeze / 'payload_manifest.json'
        data = json.loads(payload.read_text())
        data.update(copied_bytes=19, program_fnv1a32='cc069872',
                    program_sha256=sha(self.freeze / 'cd/PROGRAM.BIN'),
                    console_mode_enabled=True, console_cd_compression_enabled=True)
        data['boot_program_transport'] = dict(encoding='JOLZ', logical_name='PROGRAM.BIN',
            logical_bytes=19, logical_sha256=data['program_sha256'], logical_fnv1a32='cc069872',
            stored_name='BOOTPG.BIN', stored_bytes=12, stored_sha256=sha(self.freeze / 'cd/BOOTPG.BIN'),
            codec_sha256='a' * 64, round_trip_verified=True)
        payload.write_text(json.dumps(data))
        self.refresh_frozen_inputs(self.header_names + ['payload_manifest.json', 'cd/PROGRAM.BIN', 'cd/BOOTPG.BIN'])

    def test_jolz_package_retains_raw_and_auxiliary_and_verifies_generated_header(self):
        self.add_boot_transport()
        result = self.package()
        self.assertEqual(result['compiled_generated_inputs_verified'], 1)
        with zipfile.ZipFile(self.output) as archive:
            self.assertEqual(archive.read('build/cd/PROGRAM.BIN'), b'A' * 19)
            self.assertEqual(archive.read('build/cd/BOOTPG.BIN'), b'JOLZ' + bytes.fromhex('000000138041000f'))
            self.assertEqual(archive.read('build/payload_generated.h'), archive.read('build/' + self.header_names[1]))

    def test_jolz_metadata_must_identify_the_prepared_and_frozen_bytes(self):
        self.add_boot_transport()
        path = self.freeze / 'payload_manifest.json'
        baseline = path.read_text()
        for key, bad in [('encoding', 'TWZ1'), ('logical_name', 'BOOTPG.BIN'), ('stored_name', 'OTHER.BIN'),
                         ('logical_bytes', 18), ('stored_bytes', 10), ('logical_sha256', 'b' * 64),
                         ('stored_sha256', 'c' * 64), ('logical_fnv1a32', '00000001'), ('round_trip_verified', False)]:
            with self.subTest(key=key):
                payload = json.loads(baseline)
                payload['boot_program_transport'][key] = bad
                path.write_text(json.dumps(payload))
                self.refresh_frozen_inputs(['payload_manifest.json'])
                self.rejected_before_zip()

    def test_jolz_requires_both_frozen_files_and_exact_generated_macro(self):
        self.add_boot_transport()
        names = self.header_names + ['cd/PROGRAM.BIN', 'cd/BOOTPG.BIN']
        originals = {name: (self.freeze / name).read_bytes() for name in names}
        for mode in ('missing_macro', 'changed_macro', 'changed_kernel_constant', 'missing_snapshot',
                     'missing_raw', 'changed_raw', 'missing_auxiliary', 'changed_auxiliary'):
            with self.subTest(mode=mode):
                self.output.unlink(missing_ok=True)
                for name, data in originals.items():
                    (self.freeze / name).write_bytes(data)
                if mode in ('missing_macro', 'changed_macro', 'changed_kernel_constant'):
                    for name in self.header_names:
                        data = originals[name]
                        if mode == 'changed_kernel_constant':
                            data = data.replace(b'KERNEL_BYTES 8u', b'KERNEL_BYTES 9u')
                        else:
                            new = b'' if mode == 'missing_macro' else b'#define TWC_BOOT_PROGRAM_JOLZ 2\n'
                            data = data.replace(b'#define TWC_BOOT_PROGRAM_JOLZ 1\n', new)
                        (self.freeze / name).write_bytes(data)
                elif mode == 'missing_snapshot':
                    (self.freeze / self.header_names[1]).unlink()
                else:
                    name = 'cd/PROGRAM.BIN' if mode.endswith('raw') else 'cd/BOOTPG.BIN'
                    if mode.startswith('missing'):
                        (self.freeze / name).unlink()
                    else:
                        (self.freeze / name).write_bytes(originals[name][:-1] + b'z')
                self.refresh_frozen_inputs(names)
                self.rejected_before_zip()

    def test_jolz_auxiliary_must_be_present_in_package_inventory(self):
        self.add_boot_transport()
        path = self.freeze / 'freeze_manifest.json'
        data = json.loads(path.read_text())
        data['files'] = [r for r in data['files'] if r['path'] != 'cd/BOOTPG.BIN']
        path.write_text(json.dumps(data))
        self.audit['freeze']['inventory_sha256'] = sha(path)
        self.refresh_audit()
        self.rejected_before_zip()

    def test_jolz_recomputes_fnv_even_if_payload_transport_and_macros_agree(self):
        self.add_boot_transport()
        manifest = self.freeze / 'payload_manifest.json'
        data = json.loads(manifest.read_text())
        data['boot_program_transport']['logical_fnv1a32'] = data['program_fnv1a32'] = '12345678'
        manifest.write_text(json.dumps(data))
        for name in self.header_names:
            header = self.freeze / name
            header.write_text(header.read_text().replace('0xcc069872u', '0x12345678u'))
        self.refresh_frozen_inputs(self.header_names + ['payload_manifest.json'])
        self.rejected_before_zip()

    def test_rehashed_auxiliary_still_requires_correct_jolz_header(self):
        self.add_boot_transport()
        path = self.freeze / 'cd/BOOTPG.BIN'
        original = path.read_bytes()
        manifest = self.freeze / 'payload_manifest.json'
        for prefix in (b'BAD!' + original[4:8], b'JOLZ' + bytes.fromhex('00000012')):
            with self.subTest(prefix=prefix):
                path.write_bytes(prefix + original[8:])
                data = json.loads(manifest.read_text())
                data['boot_program_transport']['stored_sha256'] = sha(path)
                manifest.write_text(json.dumps(data))
                self.refresh_frozen_inputs(['cd/BOOTPG.BIN', 'payload_manifest.json'])
                self.rejected_before_zip()

    def test_generated_header_is_verified_as_a_derived_input(self):
        self.add_generated_header()
        result = self.package()
        self.assertEqual(result['compiled_source_files_matched'], 1)
        self.assertEqual(result['compiled_generated_inputs_verified'], 1)
        with zipfile.ZipFile(self.output) as archive:
            manifest = json.loads(archive.read('MANIFEST.json'))
            self.assertEqual(len(manifest['compiled_generated_inputs']), 1)
            self.assertEqual(archive.read('build/payload_generated.h'), archive.read(
                'build/source_snapshot/native_cd_r03/original_boot/payload_generated.h'))

    def test_generated_header_copy_must_match_frozen_artifact(self):
        self.add_generated_header(snapshot='/* different compiled input */\n')
        self.rejected_before_zip()

    def test_generated_header_constants_must_match_payload_manifest(self):
        self.add_generated_header(snapshot='/* same but wrong */\n', artifact='/* same but wrong */\n')
        self.rejected_before_zip()

    def rejected_before_zip(self):
        with self.assertRaises(ValueError):
            self.package()
        self.assertFalse(self.output.exists(), 'Invalid provenance must fail before ZIP creation')

    def test_valid_identity_allows_labelled_historical_comparison_and_terminal_bios(self):
        result = self.package()
        self.assertTrue(result['verified'])
        with zipfile.ZipFile(self.output) as archive:
            manifest = json.loads(archive.read('MANIFEST.json'))
            self.assertEqual(manifest['bin_sha256'], self.acceptance['bin_sha256'])
            history = json.loads(archive.read('verification/evidence/historical_k.json'))
            self.assertNotEqual(history['bin_sha256'], manifest['bin_sha256'])
            audit = json.loads(archive.read('verification/evidence/identity.json'))
            self.assertEqual(audit['runs'][-1]['endpoint'], 'BIOS terminal')
            self.assertFalse(audit['runs'][-1]['game_continuity_claimed'])

    def test_missing_identity_audit_is_rejected(self):
        del self.acceptance['identity_audit']
        self.rejected_before_zip()

    def test_named_distribution_preserves_bin_and_rewrites_only_cue_filename(self):
        cue = self.freeze / 'game.cue'
        cue.write_text('REM FILE "game.bin" BINARY\nFILE "game.bin" BINARY\n  TRACK 01 MODE1/2352\n    INDEX 01 00:00:00\n')
        inventory = json.loads((self.freeze / 'freeze_manifest.json').read_text())
        row = next(row for row in inventory['files'] if row['path'] == 'game.cue')
        row.update(bytes=cue.stat().st_size, sha256=sha(cue))
        (self.freeze / 'freeze_manifest.json').write_text(json.dumps(inventory))
        self.audit['freeze']['inventory_sha256'] = sha(self.freeze / 'freeze_manifest.json')
        self.refresh_audit()
        self.set_target('SAROO')
        self.package('--target', 'SAROO', '--disc-name', 'TecmoWorldCup98')
        with zipfile.ZipFile(self.output) as archive:
            self.assertEqual(archive.read('SAROO/TecmoWorldCup98.bin'), b'candidate M fixture\n')
            self.assertEqual(archive.read('SAROO/TecmoWorldCup98.cue'),
                b'REM FILE "game.bin" BINARY\nFILE "TecmoWorldCup98.bin" BINARY\n  TRACK 01 MODE1/2352\n    INDEX 01 00:00:00\n')
            self.assertNotIn('MODE/game.bin', archive.namelist())
            manifest = json.loads(archive.read('MANIFEST.json'))
            self.assertEqual(manifest['distribution']['target'], 'SAROO')
            self.assertEqual(manifest['distribution']['disc_name'], 'TecmoWorldCup98')
            self.assertEqual(manifest['bin_sha256'], self.acceptance['bin_sha256'])

    def test_distribution_name_cannot_escape_target_folder(self):
        with self.assertRaises((ValueError, SystemExit)):
            self.package('--target', 'CD_MODE', '--disc-name', '../escape')
        self.assertFalse(self.output.exists())

    def test_cd_profile_cannot_be_published_as_saroo(self):
        self.set_target('CD_MODE')
        with self.assertRaises(ValueError):
            self.package('--target', 'SAROO', '--disc-name', 'TecmoWorldCup98')
        self.assertFalse(self.output.exists())

    def test_cue_cannot_reference_an_unverified_second_image(self):
        cue = self.freeze / 'game.cue'
        cue.write_text('FILE "other.bin" BINARY\n')
        inventory = json.loads((self.freeze / 'freeze_manifest.json').read_text())
        row = next(row for row in inventory['files'] if row['path'] == 'game.cue')
        row.update(bytes=cue.stat().st_size, sha256=sha(cue))
        (self.freeze / 'freeze_manifest.json').write_text(json.dumps(inventory))
        self.audit['freeze']['inventory_sha256'] = sha(self.freeze / 'freeze_manifest.json')
        self.refresh_audit()
        self.set_target('CD_MODE')
        with self.assertRaises(ValueError):
            self.package('--target', 'CD_MODE', '--disc-name', 'TecmoWorldCup98')
        self.assertFalse(self.output.exists())

    def test_audit_from_another_candidate_is_rejected(self):
        self.audit['freeze']['bin_sha256'] = 'b' * 64
        self.refresh_audit()
        self.rejected_before_zip()

    def test_identity_audit_must_be_in_the_evidence_index(self):
        self.index['files'] = self.index['files'][1:]
        self.rejected_before_zip()

    def test_acceptance_audit_hash_must_match_the_index(self):
        self.acceptance['identity_audit']['sha256'] = 'b' * 64
        self.rejected_before_zip()

    def test_identity_payload_manifest_must_match_the_freeze(self):
        self.audit['freeze']['manifest_sha256'] = 'b' * 64
        self.refresh_audit()
        self.rejected_before_zip()

    def test_identity_inventory_must_match_the_freeze(self):
        self.audit['freeze']['inventory_sha256'] = 'b' * 64
        self.refresh_audit()
        self.rejected_before_zip()

    def test_required_runs_must_be_declared(self):
        del self.acceptance['required_runs']
        self.rejected_before_zip()

    def test_a_required_run_cannot_be_missing_from_the_audit(self):
        self.acceptance['required_runs'].append('m_resumed')
        self.rejected_before_zip()

    def test_a_passed_audit_run_cannot_be_omitted_from_required_runs(self):
        self.acceptance['required_runs'].remove('m_menu')
        self.rejected_before_zip()

    def test_pending_run_is_not_a_pass(self):
        self.audit['runs'][1]['status'] = 'pending'
        self.refresh_audit()
        self.rejected_before_zip()

    def test_terminal_bios_cannot_claim_native_game_continuity(self):
        self.audit['runs'][-1]['game_continuity_claimed'] = True
        self.refresh_audit()
        self.rejected_before_zip()

    def test_overall_audit_must_pass(self):
        self.audit['status'] = 'pending'
        self.refresh_audit()
        self.rejected_before_zip()

    def test_audit_freeze_must_pass(self):
        self.audit['freeze']['status'] = 'fail'
        self.refresh_audit()
        self.rejected_before_zip()


if __name__ == '__main__':
    unittest.main()
