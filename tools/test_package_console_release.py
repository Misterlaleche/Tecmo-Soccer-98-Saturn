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
        inventory = json.loads((self.freeze / 'freeze_manifest.json').read_text())
        for name in ['payload_manifest.json', 'payload_generated.h',
                     'source_snapshot/native_cd_r03/original_boot/payload_generated.h']:
            inventory['files'] = [r for r in inventory['files'] if r['path'] != name]
            path = self.freeze / name
            inventory['files'].append(dict(path=name, bytes=path.stat().st_size, sha256=sha(path)))
        (self.freeze / 'freeze_manifest.json').write_text(json.dumps(inventory))
        self.audit['freeze'].update(manifest_sha256=sha(payload),
            inventory_sha256=sha(self.freeze / 'freeze_manifest.json'))
        self.refresh_audit()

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
