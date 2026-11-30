"""Exercise MOTION through the actual reader with the audited World Cup bytes."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from test_boot_presentation import function
from test_table_transport import BOOT, EPR, MOTION, HELPER


class MotionReuse(unittest.TestCase):
    def test_guarded_restore_and_fallback_in_packed_kit_and_raw_profiles(self):
        if not (MOTION.exists() and EPR.exists()):
            self.skipTest("Local World Cup assets required")
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            build = project / "build"
            build.mkdir()
            subprocess.run([sys.executable, str(HELPER), "prepare", "--epr", str(EPR),
                            "--project", str(project)], check=True)
            sys.path.insert(0, str(BOOT / "console"))
            try:
                from pack_assets import pack
                packed = project / "motion.twz"
                packed.write_bytes(pack(MOTION.read_bytes(), motion=True))
            finally:
                sys.path.pop(0)
            source = (BOOT / "kernel.c").read_text()
            names = ("twc_kernel_fnv", "destination_capacity", "valid_name_pointer", "read_fail", "read_file")
            (build / "reader.inc").write_text("\n".join(function(source, name) for name in names))
            for compression, kit in ((0, 0), (1, 0), (1, 1)):
                with self.subTest(compression=compression, kit=kit):
                    exe = project / "reader"
                    subprocess.run(["cc", "-O2", "-std=c99", "-Wall", "-Wextra", "-Werror",
                        "-Wno-pointer-to-int-cast", "-DTWC_CONSOLE_MODE=1", "-DTWC_COMPACT_DIAGNOSTICS=1",
                        f"-DTWC_CONSOLE_CD_COMPRESSION={compression}", f"-DTWC_CONSOLE_KIT_CACHE={kit}",
                        "-I"+str(BOOT), "-I"+str(BOOT/"backend"), "-I"+str(BOOT/"console"), "-I"+str(build),
                        str(BOOT/"console/tests/test_motion_reuse.c"),
                        *([str(BOOT/"console"/source) for source in ("motion_reuse.c", "transport.c", "lz_codec.c")]
                          if compression else []), "-o", str(exe)], check=True)
                    subprocess.run([str(exe), str(MOTION), str(packed), str(build/"STREAMS.BIN")], check=True)
