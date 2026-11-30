"""Prepare private TWZ1/TWZ2 streams before linking and bind them to the final PROGRAM and MOTION resources."""
import argparse
import json
from pathlib import Path
import sys

from boot_program import replace_bytes
from pack_assets import fnv, pack, unpack

BOOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BOOT))
from prepare_payload import EPR_SHA256, sha

FILE = "STREAMS.BIN"
REPORT = "streams.json"
HEADER = "streams_generated.h"
NAMES = ("ACCT_TBL", "CAPA_TBL")


MOTION_SHA = "fa90cc203f727ecca1c07508625c7da18f264bff9b349896569dfbd7d508a24e"
MOTION_PATH = BOOT.parent / "assets/filesystem/MOTION.DAT"
MOTION_PARTS = (
    ("MOTION_PREFIX", 0, 0x38000, 0x2d4ac117, "c4ee42a70a0a051793590ef4c55b93a18ffb1867bbc95fe11869dac95ba4a64f"),
    ("MOTION_PATCH", 0x67800, 0xd000, 0xed52836d, "b12e87d8bee5e0a93beba06d213843c6e7a013ccc7fbc9e06653482dcdaeb253"),
)


def checked_motion(path):
    data = path.read_bytes()
    if len(data) != 547512 or sha(data) != MOTION_SHA:
        raise ValueError("Stream transport requires the verified whole MOTION.DAT")
    return data


def tables():
    contract = json.loads((BOOT / "adapters/adapter_contract.json").read_bytes())
    by_name = {entry["name"]: entry for entry in contract["tables"]}
    if not contract["passed"] or contract["source_epr_sha256"] != EPR_SHA256:
        raise ValueError("Unverified table contract")
    return [by_name[name] for name in NAMES]


def header(report):
    lines = ["/* Generated from hash-checked source before SH-2 compilation. */",
             f"#define TWC_STREAM_FILE_BYTES {report['stored_bytes']}u",
             "static const struct TwcStreamPart parts[] = {"]
    for row in report["parts"]:
        lines.append("    {%du, %du, %du, 0x%su}," % (
            row["offset"], row["stored_bytes"], row["raw_bytes"], row["fnv1a32"]))
    return ("\n".join(lines) + "\n};\n").encode()


def json_bytes(value):
    return (json.dumps(value, indent=2) + "\n").encode()


def spans(program, motion):
    for table in tables():
        start = table["program_file_offset"]
        yield (table["name"], program, "program_offset", start, table["bytes"],
               table["fnv1a32"], table["sha256"])
    for name, start, size, checksum, digest in MOTION_PARTS:
        yield name, motion, "motion_offset", start, size, checksum, digest


def prepare(project, epr_path, motion_path):
    source = epr_path.read_bytes()
    if sha(source) != EPR_SHA256:
        raise ValueError("Table transport requires the verified World Cup EPR")
    motion = checked_motion(motion_path)
    blob = bytearray()
    parts = []
    for name, data, key, start, size, checksum, digest in spans(source[0x4000:], motion):
        raw = data[start:start + size]
        if len(raw) != size or sha(raw) != digest or fnv(raw) != checksum:
            raise ValueError("Stream source differs from its contract: " + name)
        encoding = "TWZ2" if key == "motion_offset" else "TWZ1"
        encoded = pack(raw, motion=encoding == "TWZ2")  # verifies the complete logical source
        if len(encoded) >= size:
            raise ValueError("Stream transport exceeds its in-place destination")
        blob.extend(bytes(-len(blob) % 2048))
        parts.append({"name": name, "encoding": encoding, "offset": len(blob), "stored_bytes": len(encoded),
                      "raw_bytes": size, "fnv1a32": f"{checksum:08x}", "raw_sha256": digest, key: start})
        blob.extend(encoded)
    report = {"encoding": "TWZ1/TWZ2", "stored_name": FILE, "iso_version": 1, "stored_bytes": len(blob),
              "stored_sha256": sha(blob), "source_epr_sha256": EPR_SHA256, "source_motion_sha256": MOTION_SHA,
              "parts": parts}
    build = project / "build"
    for name, data in ((FILE, blob), (HEADER, header(report)), (REPORT, json_bytes(report))):
        replace_bytes(build, build / name, data)


def verify_parts(blob, report, program, motion):
    if (report["encoding"], report["stored_name"], report["iso_version"], report["stored_bytes"],
        report["stored_sha256"], report["source_epr_sha256"]) != ("TWZ1/TWZ2", FILE, 1, len(blob), sha(blob), EPR_SHA256):
        raise ValueError("Prepared stream container identity differs")
    if report["source_motion_sha256"] != MOTION_SHA or len(report["parts"]) != len(NAMES) + len(MOTION_PARTS):
        raise ValueError("Incomplete stream transport")
    end = 0
    for row, span in zip(report["parts"], spans(program, motion)):
        name, source, key, start, size, checksum, digest = span
        offset = (end + 2047) & ~2047
        expected = (name, offset, size, f"{checksum:08x}", digest, start)
        if tuple(row[k] for k in ("name", "offset", "raw_bytes", "fnv1a32", "raw_sha256", key)) != expected:
            raise ValueError("Stream descriptor differs from source contract")
        stored = row["stored_bytes"]
        if not 20 <= stored < size or stored % 4 or offset + stored > len(blob) or any(blob[end:offset]):
            raise ValueError("Invalid stream extent")
        end = offset + stored
        encoded = blob[offset:end]
        encoding = "TWZ2" if key == "motion_offset" else "TWZ1"
        if row.get("encoding") != encoding or encoded[-20:-16] != encoding.encode("ascii"):
            raise ValueError("Unexpected stream transport format")
        if int.from_bytes(encoded[-16:-12], "big") != size:
            raise ValueError("Invalid stream logical length")
        raw = unpack(encoded)
        if raw != source[start:start + size] or sha(raw) != digest:
            raise ValueError("Decoded stream differs from final resource span")


    if end != len(blob):
        raise ValueError("Unexpected trailing stream bytes")


def install(project, enabled):
    build, cd = project / "build", project / "cd"
    manifest = project / "payload_manifest.json"
    payload = json.loads(manifest.read_bytes())
    if any(row["name"] == FILE for row in payload["resources"]):
        raise ValueError("Stream filename collides with catalog")
    if payload.pop("stream_transport", None):
        payload["expected_iso_file_count"] -= 1
    for directory, names in ((build, (FILE, HEADER, REPORT)), (cd, (FILE,)), (project, (FILE, manifest.name))):
        for name in names:
            (directory / (name + ".tmp")).unlink(missing_ok=True)
    if enabled:
        if not payload["console_mode_enabled"] or payload["expected_iso_file_count"] >= 256:
            raise ValueError("Table transport requires a console disc with a free Jo root entry")
        blob = (build / FILE).read_bytes()
        receipt = (build / REPORT).read_bytes()
        report = json.loads(receipt)
        verify_parts(blob, report, (cd / "PROGRAM.BIN").read_bytes(), checked_motion(cd / "MOTION.DAT"))
        compiled = (build / HEADER).read_bytes()
        if header(report) != compiled:
            raise ValueError("Stream constants differ from the prepared header")
        payload["stream_transport"] = dict(report, manifest="build/" + REPORT, manifest_sha256=sha(receipt),
                                           header="build/" + HEADER, header_sha256=sha(compiled),
                                           final_program_spans_verified=True, final_motion_spans_verified=True)
        payload["expected_iso_file_count"] += 1
        replace_bytes(project, cd / FILE, blob)
    else:
        for path in (build / FILE, build / HEADER, build / REPORT, cd / FILE):
            path.unlink(missing_ok=True)
    replace_bytes(project, manifest, json_bytes(payload))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "install", "raw"))
    parser.add_argument("--project", type=Path, required=True)
    parser.add_argument("--epr", type=Path)
    parser.add_argument("--motion", type=Path, default=MOTION_PATH)
    args = parser.parse_args()
    if args.action == "prepare":
        if args.epr is None:
            parser.error("prepare requires --epr")
        prepare(args.project, args.epr, args.motion)
    else:
        install(args.project, args.action == "install")
