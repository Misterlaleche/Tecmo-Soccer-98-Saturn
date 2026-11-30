"""Exercise the production reader and register driver, including tail guards."""
import pathlib
import subprocess
import tempfile
import unittest

BACKEND = pathlib.Path(__file__).resolve().parents[1] / 'backend'

class FastPathTests(unittest.TestCase):
    def run_host(self, sources, definitions=(), compression=1):
        with tempfile.TemporaryDirectory() as tmp:
            exe = pathlib.Path(tmp)/'check'
            cmd = ['cc', '-std=c99', '-O2', '-Wall', '-Wextra', '-Werror',
                   '-DTWC_CONSOLE_MODE=1', f'-DTWC_CONSOLE_CD_COMPRESSION={compression}', *definitions,
                   *[str(BACKEND/s) for s in sources], '-o', str(exe)]
            subprocess.run(cmd, check=True, capture_output=True, text=True)
            result = subprocess.run([str(exe)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stdout+result.stderr)
            self.assertIn('0 failures', result.stdout)

    def test_exact_reader(self):
        self.run_host(['test_cd_burst_reader.c', 'twc_cd_reader.c'])

    def test_exact_name_index(self):
        self.run_host(['test_cd_fast_index.c', 'twc_cd_reader.c'])

    def test_raw_name_index(self):
        self.run_host(['test_cd_fast_index.c', 'twc_cd_reader.c'], compression=0)

    def test_exact_register_driver(self):
        self.run_host(['test_cd_hw.c', 'twc_cd_hw.c'],
                      ['-DTWC_CD_HW_HOST_TEST=1'])

if __name__ == '__main__':
    unittest.main()
