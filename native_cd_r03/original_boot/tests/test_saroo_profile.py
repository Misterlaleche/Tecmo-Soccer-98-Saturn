"""The explicit SAROO target keeps the cart bus and uses bounded retail BUP."""
from contextlib import redirect_stderr
from importlib.util import module_from_spec, spec_from_file_location
import io
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

BOOT = Path(__file__).resolve().parents[1]
PROFILE = ["--retail-handoff", "--game-adapters", "--native-input", "--native-backup",
           "--rtc-io-rebase", "--start-edge-latch", "--action-edge-latch", "--timing-full",
           "--transient-boot", "--input-before-intback", "--console-mode"]
BUS_HARNESS = r'''
#include <assert.h>
static volatile unsigned bus[3];
static unsigned accesses;
static volatile unsigned *reg(unsigned address)
{
    assert(address>=0x25fe00b0u && address<=0x25fe00b8u && !(address&3u));
    ++accesses;
    return bus+(address-0x25fe00b0u)/4u;
}
#define TWC_HANDOFF_R32(A) (*reg(A))
#include "handoff/twc_retail_handoff.h"
int main(void)
{
    bus[0]=0x38803880u;bus[1]=0x12345678u;bus[2]=0xabcdef12u;
    twc_retail_handoff_bus_defaults();
#if TWC_TARGET_SAROO
    assert(bus[0]==0x38803880u);
#else
    assert(bus[0]==0x1ff01ff0u);
#endif
    assert(bus[1]==0x1ff01ff0u && bus[2]==0x1fu && accesses==3);
    return 0;
}
'''


class SarooProfile(unittest.TestCase):
    def compile_and_run(self, sources, saroo, extra=()):
        with tempfile.TemporaryDirectory(prefix="twc-saroo-") as name:
            directory=Path(name); binary=directory/"test"
            resolved=[]
            for index,source in enumerate(sources):
                if isinstance(source,Path):resolved.append(str(source))
                else:
                    path=directory/f"source{index}.c";path.write_text(source);resolved.append(str(path))
            command=[shutil.which("cc") or "cc","-std=c99","-O2","-Wall","-Wextra","-Werror",
                     f"-DTWC_TARGET_SAROO={saroo}","-I",str(BOOT),"-I",str(BOOT/"console"),
                     *extra,*resolved,"-o",str(binary)]
            compiled=subprocess.run(command,capture_output=True,text=True)
            self.assertEqual(compiled.returncode,0,compiled.stdout+compiled.stderr)
            result=subprocess.run([str(binary)],capture_output=True,text=True)
            self.assertEqual(result.returncode,0,result.stdout+result.stderr)

    def test_retail_storage_keeps_the_live_bios_initializer(self):
        self.storage(0)

    def test_saroo_storage_ignores_cart_hook_and_keeps_all_bounds(self):
        self.storage(1)

    def storage(self,saroo):
        self.compile_and_run([BOOT/"console/test_console_storage.c",
                              BOOT/"console/console_storage.c",BOOT/"console/console_settings.c"],
                             saroo,("-DTWC_CONSOLE_STORAGE_HOST_TEST",
                                    "-DTWC_CONSOLE_STORAGE_WAIT_LIMIT=32"))

    def test_retail_bus_defaults_are_preserved(self):
        self.compile_and_run([BUS_HARNESS],0)

    def test_saroo_bus_timing_is_not_replaced_by_stv_default(self):
        self.compile_and_run([BUS_HARNESS],1)

    def test_target_is_explicit_and_requires_console_profile(self):
        spec=spec_from_file_location("saroo_build_under_test",BOOT/"build_original.py")
        module=module_from_spec(spec);spec.loader.exec_module(module)
        with redirect_stderr(io.StringIO()):
            try:
                args=module.parse_args(PROFILE+["--saroo"])
            except SystemExit:
                self.fail("The explicit --saroo production target is unavailable")
            self.assertTrue(args.saroo)
            self.assertFalse(module.parse_args(PROFILE).saroo)
            with self.assertRaises(SystemExit):module.parse_args(["--saroo"])

    def test_mixed_kernel_overlay_or_requested_targets_are_rejected(self):
        spec=spec_from_file_location("saroo_payload_under_test",BOOT/"prepare_payload.py")
        module=module_from_spec(spec);spec.loader.exec_module(module)
        verify=getattr(module,"verify_target_profile",None)
        self.assertIsNotNone(verify,"Mastering must reject mixed target artifacts")
        retail={"_twc_target_saroo":{"address":0,"bytes":0}}
        saroo={"_twc_target_saroo":{"address":1,"bytes":0}}
        self.assertEqual(verify(retail,retail,False)["name"],"CD_MODE")
        self.assertEqual(verify(saroo,saroo,True)["name"],"SAROO")
        for kernel,overlay,flag in ((retail,saroo,False),(saroo,retail,True),
                                    (retail,retail,True),(saroo,saroo,False),
                                    ({},retail,False),(saroo,{},True)):
            with self.subTest(kernel=kernel,overlay=overlay,flag=flag):
                with self.assertRaises(ValueError):verify(kernel,overlay,flag)


if __name__=="__main__":unittest.main()
