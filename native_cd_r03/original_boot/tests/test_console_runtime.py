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

    def test_scope_reuses_existing_word_without_growing_runtime_state(self): self.check('state_layout')
    def test_actual_bytes_and_clamping(self): self.check('progress')
    def test_hidden_map_never_restores_stale_scene(self): self.check('hidden')
    def test_restores_current_shadow_registers(self): self.check('shadow')
    def test_first_capa_and_stale_completion(self): self.check('capa')
    def test_first_safe_sgl_vblank_before_black_offset(self): self.check('first_vblank')
    def test_title_return_is_outside_loading_scope(self): self.check('return')
    def test_black_read_and_stale_callers_do_not_grant_loading_scope(self): self.check('scope_exclusions')
    def test_mode_boundaries_allow_direct_two_player_and_retained_view_rounds(self): self.check('mode_scope')
    def test_selector_and_interactive_view_reads_remain_excluded(self): self.check('selector_view')
    def test_late_join_cancels_pending_or_visible_view_loading_before_selector_io(self): self.check('view_restart')
    def test_boot_scope_closes_at_first_tecmo_task_and_never_rearms_on_read(self): self.check('boot_scope')
    def test_match_scope_closes_at_fade_in_or_scene_exit(self): self.check('match_scope')
    def test_only_confirmed_view_grants_match_loading_before_native_fade(self): self.check('view_preload')
    def test_sgl_busy_and_other_display_owners(self): self.check('unsafe')
    def test_pause_restores_map_and_borrows_only864_bytes(self): self.check('pause')
    def test_join_preserves_original_return_and_pointer_table(self): self.check('join')
    def test_native_font_descriptor_width_and_two_rows(self): self.check('font')
    def test_fixed_labels_match_native_widths_in_both_font_modes(self): self.check('labels')
    def test_every_progress_segment_boundary(self): self.check('segments')


if __name__ == '__main__': unittest.main()
