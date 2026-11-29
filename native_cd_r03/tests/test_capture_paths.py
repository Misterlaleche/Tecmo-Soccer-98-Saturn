"""A resumed video must override absolute writable paths in a copied config."""
import importlib.util
from pathlib import Path
import unittest

TOOLS = Path(__file__).resolve().parents[1] / "tools"
spec = importlib.util.spec_from_file_location("video_capture_paths", TOOLS / "capture_resume.py")
capture = importlib.util.module_from_spec(spec)
spec.loader.exec_module(capture)


class CapturePaths(unittest.TestCase):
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
