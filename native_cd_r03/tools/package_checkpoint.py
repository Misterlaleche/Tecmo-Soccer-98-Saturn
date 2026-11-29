#!/usr/bin/env python3
"""Package only reproducible source, frozen images and selected R03 evidence."""
from pathlib import Path
import hashlib
import json
import zipfile

ROOT = Path(__file__).resolve().parents[2]
NAME = "TecmoWorldCup98_Saturn_MODE_CD_R03_20261129"
OUT = ROOT / "deliverables" / (NAME + ".zip")
SKIP_PARTS = {"__pycache__", "emulator_state", "sdk", "python_deps", "private_stv_reference", "reference"}
SKIP_SUFFIX = {".o", ".pyc", ".mca", ".mov", ".AppImage"}


def wanted(path):
    relative = path.relative_to(ROOT / "native_cd_r03")
    if set(relative.parts) & SKIP_PARTS or path.suffix in SKIP_SUFFIX:
        return False
    if path.name == "package_manifest.json":
        return False
    if relative.parts[0] == "original_boot":
        # The BINs and exact kernel snapshots are retained. The ISO/raw and
        # exported CD directory are reproducible duplicates of these sources.
        if "cd" in relative.parts or path.suffix in {".iso", ".raw"}:
            return False
        if "build" in relative.parts and "snapshots" in relative.parts:
            return path.suffix in {".elf", ".bin", ".map", ".json"}
    if "run01" in relative.parts and "evidence" in relative.parts and path.suffix in {".mp4", ".png"}:
        return False
    if "build" in relative.parts and path.suffix not in {".json", ".log", ".map", ".ld"}:
        return False
    if path.name in {"decode_stream", "test_reader", "test_reader_asan", "test_checks", "capture.mov"}:
        return False
    return True


def main():
    checks = [
        ("native_cd_r03/runtime/evidence/run02/verified_execution.json", "passed"),
        ("native_cd_r03/direct_cd_probe/evidence/run01/verified_cd.json", "passed"),
        ("native_cd_r03/boot_analysis/probe/evidence/run02/verified_execution.json", "all_checks_passed"),
        ("native_cd_r03/original_boot/evidence/run01/independent_validation.json", "passed"),
        ("native_cd_r03/original_boot/evidence/run02/independent_validation.json", "passed"),
    ]
    for name, key in checks:
        report = json.loads((ROOT / name).read_text())
        if report.get(key) is not True:
            raise SystemExit(f"Required execution evidence missing: {name}:{key}")
    files = {p for p in (ROOT / "native_cd_r03").rglob("*") if p.is_file() and wanted(p)}
    for name in ["build_project.py", "setup_sdk.py", "run_headless.py", "read_state_memory.py", "audit_disc.py", "bin/mkisofs"]:
        files.add(ROOT / "cd_environment" / name)
    for directory in ["cd_environment/python_deps", "research_hw/dasm"]:
        for p in (ROOT / directory).rglob("*"):
            if p.is_file() and "__pycache__" not in p.parts and p.suffix not in SKIP_SUFFIX and p.name != "sh2_dasm":
                files.add(p)
    files.add(ROOT / "intake_r02/catalog/catalog.json")
    files.add(ROOT / "research_hw/manifest.json")
    files.add(ROOT / "research_hw/dasm/PROVENANCE.md")
    records = []
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        archive.writestr(NAME + "/LEEME.md", (ROOT / "native_cd_r03/README_ES.md").read_bytes())
        for p in sorted(files):
            data = p.read_bytes()
            relative = p.relative_to(ROOT).as_posix()
            archive.writestr(NAME + "/" + relative, data)
            records.append(dict(path=relative, bytes=len(data), sha256=hashlib.sha256(data).hexdigest()))
        manifest = dict(schema=2, status="Original resources and independent CD transport execute; original full startup passes628 and reaches610; full game remains incomplete", files=records)
        archive.writestr(NAME + "/MANIFEST.json", json.dumps(manifest, indent=2) + "\n")
    with zipfile.ZipFile(OUT) as check:
        bad = check.testzip()
        if bad:
            raise ValueError("ZIP CRC failure: " + bad)
    result = dict(path=str(OUT), bytes=OUT.stat().st_size,
                  sha256=hashlib.file_digest(OUT.open("rb"), "sha256").hexdigest(), files=len(records) + 2)
    (ROOT / "native_cd_r03/package_manifest.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result))


if __name__ == "__main__":
    main()
