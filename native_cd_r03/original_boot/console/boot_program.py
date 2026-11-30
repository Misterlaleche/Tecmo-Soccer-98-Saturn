"""Master the Jo bootstrap transport from the final patched program."""
import argparse
import hashlib
import json
from pathlib import Path
import runpy

from pack_assets import fnv

BOOT_FILE = "BOOTPG.BIN"
BOOT_DEFINE = "#define TWC_BOOT_PROGRAM_JOLZ 1\n"


def replace_bytes(project, path, data):
    # Keep incomplete writes outside the tree mkisofs recursively enumerates.
    temporary = project / (path.name + ".tmp")
    temporary.write_bytes(data)
    temporary.replace(path)


def master(project, codec_path, enabled):
    manifest = project / "payload_manifest.json"
    report = json.loads(manifest.read_bytes())
    header = project / "payload_generated.h"
    defines = header.read_text().replace(BOOT_DEFINE, "")
    target = project / "cd" / BOOT_FILE
    if any(row["name"] == BOOT_FILE for row in report["resources"]):
        raise ValueError("Boot transport filename collides with original resource")
    # A previous helper could be interrupted with a partial file inside cd/.
    target.with_suffix(".BIN.tmp").unlink(missing_ok=True)
    (project / (BOOT_FILE + ".tmp")).unlink(missing_ok=True)
    if report.pop("boot_program_transport", None):
        report["expected_iso_file_count"] -= 1
    if enabled:
        if not report["console_mode_enabled"] or report["expected_iso_file_count"] + 1 > 256:
            raise ValueError("Boot transport requires the console profile and a free Jo root entry")
        raw = (project / "cd/PROGRAM.BIN").read_bytes()
        sha = hashlib.sha256(raw).hexdigest()
        checksum = f"{fnv(raw):08x}"
        if (len(raw), sha, checksum) != (report["copied_bytes"], report["program_sha256"], report["program_fnv1a32"]):
            raise ValueError("PROGRAM.BIN differs from the prepared program identity")
        codec = runpy.run_path(str(codec_path))
        packed = codec["compress_file"](raw)
        if (packed[:4] != b"JOLZ" or len(packed) < 8 or int.from_bytes(packed[4:8], "big") != len(raw)
                or len(packed) >= len(raw)):
            raise ValueError("Invalid JOLZ header or stored length")
        try:
            decoded = codec["decompress"](packed[4:])
        except IndexError as exc:
            raise ValueError("Invalid JOLZ token stream") from exc
        if decoded != raw:
            raise ValueError("Boot transport round-trip differs from PROGRAM.BIN")
        report["boot_program_transport"] = {
            "encoding": "JOLZ", "logical_name": "PROGRAM.BIN", "logical_bytes": len(raw),
            "logical_sha256": sha, "logical_fnv1a32": checksum,
            "stored_name": BOOT_FILE, "stored_bytes": len(packed), "stored_sha256": hashlib.sha256(packed).hexdigest(),
            "codec_sha256": hashlib.sha256(codec_path.read_bytes()).hexdigest(), "round_trip_verified": True,
        }
        report["expected_iso_file_count"] += 1
        defines += BOOT_DEFINE
        replace_bytes(project, target, packed)
    else:
        target.unlink(missing_ok=True)
    replace_bytes(project, header, defines.encode())
    replace_bytes(project, manifest, (json.dumps(report, indent=2) + "\n").encode())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", type=Path, required=True)
    parser.add_argument("--codec", type=Path, required=True)
    parser.add_argument("--jolz", action="store_true")
    args = parser.parse_args()
    master(args.project, args.codec, args.jolz)
