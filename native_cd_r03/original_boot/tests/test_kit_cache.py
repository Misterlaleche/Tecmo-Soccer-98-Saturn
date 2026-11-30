"""Execute cache C against real byte arrays, guarded Saturn addresses and FNV."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


class KitCacheTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        compiler = shutil.which("cc")
        if not compiler:
            raise unittest.SkipTest("A host C compiler is required")
        cls.temporary = tempfile.TemporaryDirectory(prefix="twc-kit-cache-")
        cls.binary = Path(cls.temporary.name) / "kit-cache-test"
        console = Path(__file__).resolve().parents[1] / "console"
        subprocess.run([compiler, "-std=c99", "-O2", "-Wall", "-Wextra",
                        "-Wno-unused-function", "-Werror",
                        "-DTWC_CONSOLE_MODE=1", "-DTWC_CONSOLE_CD_COMPRESSION=0",
                        str(console / "tests/test_kit_cache.c"),
                        str(console.parent / "backend/twc_cd_reader.c"),
                        "-o", str(cls.binary)], check=True)

    @classmethod
    def tearDownClass(cls):
        cls.temporary.cleanup()

    def test_cache_lifetime_bytes_and_boundaries(self):
        for case in ("cold_hit_and_canaries", "all_names_and_variants", "rejects_name_aliases",
                     "fifo_replacement_and_existing_key_updates", "strict_frame_gate_and_invalidation",
                     "reset_and_outside_gate_never_write_low_ram", "scene_load_boundary_discards_old_cache",
                     "out_of_scope_reads_invalidate_before_write", "invalid_capacity_and_alignment_are_misses",
                     "stored_hash_rejects_corrupted_payload", "hit_miss_diagnostics", "actual_native_p2_capacity"):
            with self.subTest(case=case):
                result = subprocess.run([str(self.binary), case], capture_output=True,
                                        text=True, timeout=10)
                self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
