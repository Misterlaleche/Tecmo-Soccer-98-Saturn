"""Exercise the real freestanding cell renderer without touching hardware."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


BOOT = Path(__file__).resolve().parents[1]
HARNESS = r'''
#include <assert.h>
#include <string.h>
#include "boot_status.h"

static void fill(unsigned short *p, unsigned n)
{
    unsigned i;
    for (i = 0; i < n; ++i) p[i] = 0xdead;
}

static void expect(const unsigned short *p, const char *text, unsigned n)
{
    unsigned i;
    for (i = 0; i < n; ++i) assert(p[i] == (unsigned char)text[i]);
}

static void hex_values(void)
{
    unsigned short cells[10];
    fill(cells, 10);
    twc_boot_status_hex(cells + 1, 0xffffffffu);
    expect(cells + 1, "FFFFFFFF", 8);
    twc_boot_status_hex(cells + 1, 0x62801u);
    expect(cells + 1, "00062801", 8);
    twc_boot_status_hex(cells + 1, 0x1234abcdu);
    expect(cells + 1, "1234ABCD", 8);
    twc_boot_status_hex(cells + 1, 0u);
    expect(cells + 1, "00000000", 8);
    assert(cells[0] == 0xdead && cells[9] == 0xdead);
}

static void reset_scope(void)
{
    static const unsigned rejected[][2] = {
        {0, 0x62801}, {2, 0x62801}, {0xffffffff, 0x62801},
        {1, 0}, {1, 0x62800}, {1, 0x62804}, {1, 0xffffffff},
        {1, 0x10062801}
    };
    static const char *accepted[] = {"00062801", "00062802", "00062803"};
    unsigned short cells[10];
    unsigned i, j;
    for (i = 0; i < 3; ++i) {
        fill(cells, 10);
        twc_boot_status_reset(cells + 1, 1, 0x62801u + i);
        expect(cells + 1, accepted[i], 8);
        assert(cells[0] == 0xdead && cells[9] == 0xdead);
    }
    for (i = 0; i < sizeof(rejected) / sizeof(rejected[0]); ++i) {
        fill(cells, 10);
        twc_boot_status_reset(cells + 1, rejected[i][0], rejected[i][1]);
        for (j = 0; j < 10; ++j) assert(cells[j] == 0xdead);
    }
}

static void label_bounds(void)
{
    unsigned short cells[24];
    fill(cells, 24);
    twc_boot_status_label(cells + 1, "1234567890123456789012TRUNCATE");
    expect(cells + 1, "1234567890123456789012", 22);
    twc_boot_status_label(cells + 1, "SMPC IDLE");
    expect(cells + 1, "SMPC IDLE             ", 22);
    twc_boot_status_label(cells + 1, "");
    expect(cells + 1, "                      ", 22);
    assert(cells[0] == 0xdead && cells[23] == 0xdead);
}

int main(int argc, char **argv)
{
    assert(argc == 2);
    if (!strcmp(argv[1], "hex")) hex_values();
    else if (!strcmp(argv[1], "reset")) reset_scope();
    else if (!strcmp(argv[1], "label")) label_bounds();
    else return 2;
    return 0;
}
'''


class BootStatus(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix="twc-boot-status-test-")
        cls.addClassCleanup(cls.temp.cleanup)
        directory = Path(cls.temp.name)
        source = directory / "check.c"
        source.write_text(HARNESS)
        cls.executable = directory / "check"
        compiler = shutil.which("cc")
        if compiler is None:
            raise RuntimeError("Host C compiler is required for boot-status tests")
        result = subprocess.run(
            [compiler, "-std=c99", "-Wall", "-Wextra", "-Werror",
             "-I", str(BOOT), str(source), "-o", str(cls.executable)],
            capture_output=True, text=True)
        if result.returncode:
            raise RuntimeError(result.stderr)

    def run_case(self, case):
        result = subprocess.run([str(self.executable), case],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_hex_overwrites_all_eight_cells_without_touching_neighbors(self):
        self.run_case("hex")

    def test_only_first_reset_pre_display_failures_touch_the_map(self):
        self.run_case("reset")

    def test_stage_label_is_bounded_and_erases_previous_suffix(self):
        self.run_case("label")


if __name__ == "__main__":
    unittest.main()
