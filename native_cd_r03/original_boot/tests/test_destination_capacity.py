"""Compare the actual capacity function with the independent interval contract."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

BOOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BOOT / "tests"))
from test_kernel_display_handoff import function

HARNESS = r'''
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#define TWC_CONSOLE_MODE 1
#include "kernel.h"
__FUNCTION__
static unsigned expected(unsigned address) {
    static const unsigned intervals[][2] = {
        {0x00200000u,0x002f6648u},{0x002f7000u,0x002ff000u},
        {0x002ff800u,0x00300000u},{0x06004000u,0x06100000u},
        {0x05a00000u,0x05a80000u},{0x05c00000u,0x05c80000u},
        {0x05e00000u,0x05e80000u}
    };
    address &= 0x1fffffffu;
    for(unsigned i=0;i<sizeof(intervals)/sizeof(intervals[0]);++i)
        if(address>=intervals[i][0] && address<intervals[i][1])
            return intervals[i][1]-address;
    return 0;
}
int main(void) {
    unsigned long checked=0;
    for(unsigned alias=0;alias<=0x20000000u;alias+=0x20000000u) {
        for(unsigned p=0;p<0x00300001u;++p) {
            unsigned a=p+alias;
            assert(destination_capacity((void *)(uintptr_t)a)==expected(a));++checked;
        }
        for(unsigned p=0x05800000u;p<0x06100001u;++p) {
            unsigned a=p+alias;
            assert(destination_capacity((void *)(uintptr_t)a)==expected(a));++checked;
        }
        if(alias)break;
    }
    assert(checked==25165828ul);
    printf("%lu exact byte-address/alias capacities checked\n",checked);
    return 0;
}
'''


class DestinationCapacity(unittest.TestCase):
    def test_all_low_ram_and_hardware_region_addresses_match_the_contract(self):
        source = function((BOOT / "kernel.c").read_text(), "destination_capacity")
        with tempfile.TemporaryDirectory(prefix="twc-capacity-") as directory:
            path = Path(directory)
            (path / "test.c").write_text(HARNESS.replace("__FUNCTION__", source))
            compile_result = subprocess.run(
                ["cc", "-std=c99", "-O2", "-Wall", "-Wextra", "-Wno-pointer-to-int-cast",
                 "-I", str(BOOT), str(path / "test.c"), "-o", str(path / "test")],
                capture_output=True, text=True)
            self.assertEqual(compile_result.returncode, 0, compile_result.stderr)
            result = subprocess.run([str(path / "test")], capture_output=True, text=True, timeout=15)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("25165828 exact", result.stdout)


if __name__ == "__main__":
    unittest.main()
