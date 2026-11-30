"""Derive the console launcher's core.c from the supplied Jo Engine 2026.7."""
import argparse
import hashlib
import json
from pathlib import Path
import tempfile

UPSTREAM_SHA256 = "a2d9a59e681e9348843c1303759a80e7da3f8312f74aab7f71bff9e4eb8d6982"
CONSOLE_SHA256 = "99ba8e02eb00f8596e4f1cefe8dbeaa9909685603c2b4f044e21b07155dcb47c"
INIT_ENABLE = b"    jo_core_tv_on();\n#ifdef JO_DEBUG\n    if (!is_memory_ok)"

ERROR_BEGIN = b"void            __jo_core_error(char *message, const char *function)\n{"
ERROR_END = b"\n}\n\n#ifdef JO_CORE_EXCEPTION_SCREEN"
ERROR_SUSPEND = b"    jo_core_suspend();"
ERROR_HELPERS = b"""/* Preserve the requested display state around a stock, dismissible Jo error. */
static void twc_boot_publish_error_display(const bool on)
{
    unsigned int field;
    __jo_vdp2_set_tv_display(on);
    field = jo_core_get_vblank_count();
    while (jo_core_get_vblank_count() == field)
        __jo_core_pause();
}

static void twc_boot_suspend_error(void)
{
    /* Shadow register 0 is TVMD. DISP (bit 15) may be pending a VBlank. */
    const bool hidden = (jo_vdp2_get_registers()[0] & 0x8000u) == 0;
    if (hidden)
        twc_boot_publish_error_display(true);
    jo_core_suspend();
    if (hidden)
        twc_boot_publish_error_display(false);
}

"""


def prepare(upstream, target, verify_only=False):
    data = upstream.read_bytes()
    if hashlib.sha256(data).hexdigest() != UPSTREAM_SHA256 or data.count(INIT_ENABLE) != 1:
        raise ValueError("Unexpected Jo core.c: the audited pre-filesystem display request is required")
    if target.resolve() == upstream.resolve():
        raise ValueError("Derived bootstrap source must be separate from the SDK")
    derived = data.replace(INIT_ENABLE, INIT_ENABLE.replace(b"jo_core_tv_on", b"jo_core_tv_off"))
    before, begin, rest = derived.partition(ERROR_BEGIN)
    body, end, after = rest.partition(ERROR_END)
    if not begin or not end or body.count(ERROR_SUSPEND) != 2:
        raise ValueError("Unexpected Jo default error handler")
    body = body.replace(ERROR_SUSPEND, b"    twc_boot_suspend_error();")
    derived = before + ERROR_HELPERS + begin + body + end + after
    if hashlib.sha256(derived).hexdigest() != CONSOLE_SHA256:
        raise ValueError("Unexpected derived Jo bootstrap source")
    if not target.is_file() or target.read_bytes() != derived:
        if verify_only:
            raise ValueError("Compiled bootstrap source differs from the checked derivation")
        target.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as temp:
            temp.write(derived)
        Path(temp.name).replace(target)
    return {"sdk_core_sha256": UPSTREAM_SHA256, "generated_core_sha256": CONSOLE_SHA256,
            "generator_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("upstream", type=Path)
    parser.add_argument("target", type=Path)
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args()
    print(json.dumps(prepare(args.upstream, args.target, args.verify_only)))
