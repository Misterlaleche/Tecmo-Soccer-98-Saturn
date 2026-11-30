import pathlib
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]


class RuntimeBehavior(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.binary = pathlib.Path(cls.temp.name) / 'runtime'
        subprocess.run(['cc', '-std=c99', '-O2', '-Wall', '-Wextra', '-Werror',
                        str(ROOT / 'console/tests/test_runtime.c'), '-o', str(cls.binary)], check=True)

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def check(self, name):
        result = subprocess.run([str(self.binary), name], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_diagnostic_state_keeps_historical32_byte_layout(self): self.check('state_layout')
    def test_native_startup_does_not_reset_tvmd_or_draw_second_loader(self): self.check('boot_video')
    def test_confirmed_match_preserves_sgl_rbg_and_text_map(self): self.check('match_video')
    def test_confirmed_view_preserves_sgl_video_during_reads(self): self.check('view_video')
    def test_pause_restores_map_and_borrows_only864_bytes(self): self.check('pause')
    def test_join_preserves_original_return_and_pointer_table(self): self.check('join')
    def test_pause_native_font_preserves_descriptor_width_and_two_rows(self): self.check('font')
    def test_pause_labels_match_native_widths_in_both_font_modes(self): self.check('labels')


if __name__ == '__main__': unittest.main()
