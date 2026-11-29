#!/usr/bin/env python3
"""Reconstruct local build inputs from explicitly supplied, hash-verified files.

Run from any directory. Nothing is downloaded. --verify-only makes no changes.
Existing different chips/BIOS files are never overwritten. The historical
two-archive forensic intake is not required to build this source checkout.
"""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
CHIPS = {
    "epr20819.24": (0x100000, "01fffeb510af9b3d37ff0c702f91f12562096a091a81e8afe1cef30f5dec7f2c"),
    "mpr20821.12": (0x400000, "d18b65bd0a0ed643ecb31b15da70f5ec3f22a9571d7e01f23c97309ce1de3af1"),
    "mpr20822.13": (0x400000, "94840806901d44d0d1da5fed36f039238e0503e4d6b4fbc883c59c69c2d72c40"),
    "mpr20823.14": (0x400000, "b780be75b93172c10eef5a6a8246eaf0cb2c928bcf3fc72d9b4842d88e92048d"),
    "mpr20824.15": (0x400000, "81e8849739119bfb95c0018a3dc99251739a573bd03b86188f6520007a825dfa"),
}
INPUT_HASHES = {
    "sdk_archive": "f3e6de2bb77660daa87d77068de1f6335a96b367373b8c76a302d1b371b46532",
    "appimage": "954e3b0038b5cc7bd1ca1dd0717075d07e0f0f2f97e82c693f728925589069c1",
    "bios": "96e106f740ab448cf89f0dd49dfbac7fe5391cb6bd6e14ad5e3061c13330266f",
}
STV_BIOS = {
    "epr-17952a.ic8": ("research_hw/recovered/epr-17952a.ic8", "bac5a52794cf424271f073df228e0b0eb042dede6a3b829eb49abf155e7e0137"),
    "epr-20091.ic8": ("native_cd_r03/private_stv_reference/epr-20091.ic8", "ac778ec04aaa4df296d30743536da3de31281f8ae5c94d7be433dcc84e25d85b"),
}


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def verified_chips(archive: Path) -> dict[str, bytes]:
    with zipfile.ZipFile(archive) as z:
        names = z.namelist()
        if len(names) != len(CHIPS) or set(names) != set(CHIPS):
            raise ValueError("Expected exactly the five World Cup chips; duplicates/variants are rejected")
        chips = {}
        for name, (size, expected) in CHIPS.items():
            if z.getinfo(name).file_size != size:
                raise ValueError(f"Wrong declared size: {name}")
            data = z.read(name)  # zipfile also checks the member CRC.
            if len(data) != size or digest(data) != expected:
                raise ValueError(f"Wrong chip hash or size: {name}")
            chips[name] = data
        return chips


def save_verified(path: Path, data: bytes) -> None:
    if path.is_symlink() or not path.resolve().is_relative_to(ROOT):
        raise ValueError(f"Refusing an input destination symlink or path outside this checkout: {path}")
    if path.exists():
        if path.read_bytes() != data:
            raise ValueError(f"Refusing to replace a different existing input: {path}")
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def run(*args: object) -> None:
    subprocess.run([str(x) for x in args], cwd=ROOT, check=True)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--rom-zip", type=Path, required=True)
    p.add_argument("--sdk-archive", type=Path)
    p.add_argument("--appimage", type=Path)
    p.add_argument("--bios", type=Path, help="Audited Saturn mpr-17933 BIOS for emulator runs")
    p.add_argument("--stv-bios-zip", type=Path, help="Optional original ST-V BIOS files for source-contract audits")
    p.add_argument("--verify-only", action="store_true")
    p.add_argument("--skip-assets", action="store_true", help="Extract verified inputs without decoding assets")
    args = p.parse_args()
    if bool(args.sdk_archive) != bool(args.appimage):
        p.error("--sdk-archive and --appimage are a pair for setup_sdk.py; omit both for an existing setup")
    chips = verified_chips(args.rom_zip)
    supplied = {}
    for key, expected in INPUT_HASHES.items():
        path = getattr(args, key)
        if path is not None:
            actual = digest(path.read_bytes())
            if actual != expected:
                raise ValueError(f"{key} differs from the audited input; review before changing the hash")
            supplied[key] = {"bytes": path.stat().st_size, "sha256": actual}
    extra = {}
    if args.stv_bios_zip:
        with zipfile.ZipFile(args.stv_bios_zip) as z:
            for name, (target, expected) in STV_BIOS.items():
                matches = [x for x in z.infolist() if x.filename == name]
                if len(matches) != 1 or matches[0].file_size != 0x80000:
                    raise ValueError(f"Missing/duplicate/wrong-sized ST-V audit BIOS: {name}")
                data = z.read(matches[0])
                if digest(data) != expected:
                    raise ValueError(f"Wrong ST-V audit BIOS hash: {name}")
                extra[target] = data
    report = {"schema": 1, "verified": True, "verify_only": args.verify_only,
              "rom_archive_sha256": digest(args.rom_zip.read_bytes()),
              "chips": [{"name": n, "bytes": len(b), "sha256": digest(b)} for n, b in chips.items()],
              "supplied_dependencies": supplied, "stv_audit_bios_count": len(extra),
              "assets_prepared": False}
    if not args.verify_only:
        for name, data in chips.items():
            save_verified(ROOT / "intake_r02/recovered" / name, data)
        for path, data in extra.items():
            save_verified(ROOT / path, data)
        if args.bios:
            save_verified(ROOT / "project_sources/02-mpr-17933-2-.bin", args.bios.read_bytes())
        if args.sdk_archive:
            run(sys.executable, ROOT / "cd_environment/setup_sdk.py", "--archive", args.sdk_archive.resolve(),
                "--appimage", args.appimage.resolve())
        if not args.skip_assets:
            run(sys.executable, ROOT / "native_cd_r03/asset_tools/export_assets.py", "--all-files")
            epr = ROOT / "intake_r02/recovered/epr20819.24"
            for project in ("runtime", "direct_cd_probe"):
                dest = ROOT / "native_cd_r03" / project
                run(sys.executable, dest / "prepare_importers.py", epr)
                for name in ("TECMO.DAT", "TITLE_W.BIN"):
                    shutil.copyfile(ROOT / "native_cd_r03/assets" / name, dest / "cd" / name)
            for project in ("runtime", "direct_cd_probe", "original_boot", "boot_analysis/probe"):
                dest = ROOT / "native_cd_r03" / project
                (dest / "cd").mkdir(exist_ok=True)
                for name in ("ABS.TXT", "BIB.TXT", "CPY.TXT"):
                    shutil.copyfile(dest / "cd_metadata" / name, dest / "cd" / name)
            report["assets_prepared"] = True
        (ROOT / "local_preparation.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
