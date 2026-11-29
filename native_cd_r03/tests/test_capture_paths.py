"""A resumed video must override absolute writable paths in a copied config."""
import importlib.util
from pathlib import Path
import tempfile
import unittest

TOOLS = Path(__file__).resolve().parents[1] / "tools"
spec = importlib.util.spec_from_file_location("video_capture_paths", TOOLS / "capture_resume.py")
capture = importlib.util.module_from_spec(spec)
spec.loader.exec_module(capture)


class CapturePaths(unittest.TestCase):
    def test_higher_priority_overlays_cannot_redirect_writable_paths(self):
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp)
            for relative in ("ss.cfg", "pgconfig/game.cfg"):
                path = home / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                for setting in ("filesys.path_state", "filesys.path_sav", "filesys.path_savbackup",
                                "filesys.path_pgconfig", "path_state", "path_sav"):
                    text = f"  {setting}\t/original/checkpoint\n"
                    path.write_text(text)
                    with self.subTest(relative=relative, setting=setting), self.assertRaises(ValueError):
                        capture.validate_resume_overrides(home)
                    self.assertEqual(path.read_text(), text)
                path.unlink()

    def test_base_config_paths_and_unrelated_overlay_settings_are_allowed(self):
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp)
            (home / "mednafen.cfg").write_text("filesys.path_state /previous/mcs\n")
            (home / "ss.cfg").write_text("# filesys.path_state /comment\nss.input.port1 gamepad\n")
            capture.validate_resume_overrides(home)

    def test_filename_templates_cannot_escape_the_capture_destination(self):
        defaults = {"state": "%f.%M%X", "sav": "%f.%M%x", "savbackup": "%f.%m%z%p.%x"}
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp)
            for relative in ("mednafen.cfg", "ss.cfg", "pgconfig/game.cfg"):
                path = home / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                for setting, default in defaults.items():
                    for unsafe in ("/old/source.mca", "../source/%f.%M%X", "%d%f.%M%X"):
                        path.write_text(f"filesys.fname_{setting} {unsafe}\n")
                        with self.subTest(relative=relative, setting=setting, unsafe=unsafe), self.assertRaises(ValueError):
                            capture.validate_resume_overrides(home)
                    path.write_text(f"filesys.fname_{setting} {default}\n")
                    capture.validate_resume_overrides(home)
                path.unlink()

    def test_video_output_cannot_create_a_recursive_copy_inside_source(self):
        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp) / "source"
            saves = source / "emulator_state" / "mcs"
            saves.mkdir(parents=True)
            sentinel = saves / "original.mca"
            sentinel.write_bytes(b"unchanged source")
            output = saves / "nested"
            with self.assertRaises(ValueError):
                capture.validate_output_directory(output, source)
            self.assertFalse(output.exists())
            self.assertEqual(sentinel.read_bytes(), b"unchanged source")

    def test_video_output_alias_and_existing_destination_are_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp) / "source"
            source.mkdir()
            alias = Path(temp) / "alias"
            alias.symlink_to(source, target_is_directory=True)
            for output in (source, alias / "nested", Path(temp)):
                with self.subTest(output=output), self.assertRaises(ValueError):
                    capture.validate_output_directory(output, source)
            capture.validate_output_directory(Path(temp) / "new", source)

    def test_video_launch_confines_all_saved_state_to_the_new_destination(self):
        self.assertTrue(hasattr(capture, "make_command"))
        cmd = capture.make_command(Path("/runtime/AppRun"), Path("/input/bios.bin"),
                                   Path("/disc/game.cue"), Path("/new/movie.mov"),
                                   Path("/new/emulator_state"))
        for setting, folder in (("state", "mcs"), ("sav", "sav"),
                                ("savbackup", "b"), ("pgconfig", "pgconfig")):
            with self.subTest(setting=setting):
                self.assertEqual(cmd[cmd.index("-filesys.path_" + setting) + 1],
                                 "/new/emulator_state/" + folder)
        self.assertEqual(cmd[cmd.index("-qtrecord") + 1], "/new/movie.mov")
        self.assertEqual(cmd[cmd.index("-sound") + 1], "0")
        self.assertEqual(cmd[-1], "/disc/game.cue")


if __name__ == "__main__":
    unittest.main()
