"""Build and identify the bounded, temporary console UI before the resident code."""
import hashlib
import json
import struct


def build_overlay(here, build, cc, objcopy, flags, run, *, saroo=False):
    objects = []
    for name in ("overlay_entry", "console_ui", "console_settings", "console_storage"):
        target = build / ("overlay_" + name + ".o")
        run([cc, *flags, "-fstack-usage", "-c", here / "console" / (name + ".c"), "-o", target])
        objects.append(target)
    elf, binary = build / "console_overlay.elf", build / "console_overlay.bin"
    run([cc, "-m2", "-mb", "-nostdlib", "-Wl,--gc-sections",
         f"-Wl,--defsym,_twc_target_saroo={int(saroo)}",
         "-Wl,-T," + str(here / "console/overlay.ld"),
         "-Wl,-Map," + str(build / "console_overlay.map"), *objects, "-o", elf])
    run([objcopy, "-O", "binary", "--only-section=.image", elf, binary])
    raw = binary.read_bytes()
    if not 16 < len(raw) <= 0x10000:
        raise ValueError("Console overlay does not fit its consumed-title staging region")
    header = struct.unpack_from(">4I", raw)
    if header != (0x54434f38, 1, len(raw), 0x00200010):
        raise ValueError("Console overlay header/entry differs from the fixed ABI")
    fnv = 2166136261
    for value in raw:
        fnv = ((fnv ^ value) * 16777619) & 0xffffffff
    (build / "console_generated.h").write_text(
        "/* Generated from the actual linked overlay; never hand edit. */\n"
        f"#define TWC_CONSOLE_OVERLAY_BYTES {len(raw)}u\n"
        f"#define TWC_CONSOLE_OVERLAY_FNV 0x{fnv:08x}u\n"
        "#define TWC_CONSOLE_OVERLAY_ENTRY 0x00200010u\n")
    (build / "console_overlay.json").write_text(json.dumps({
        "schema": 1, "target": "SAROO" if saroo else "CD_MODE",
        "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
        "fnv1a32": f"{fnv:08x}", "header": list(header),
        "staging_span": [0x00200000, 0x00210000],
        "bios_driver_span": [0x00210000, 0x00214000],
        "bios_work_span": [0x00214000, 0x00216078],
        "execution_is_temporary": True}, indent=2) + "\n")
