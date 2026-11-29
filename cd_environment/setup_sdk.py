#!/usr/bin/env python3
"""Extract the selected, unmodified SDK and emulator inputs into this directory."""
from pathlib import Path
import argparse
import hashlib
import json
import shutil
import subprocess
import zipfile

ROOT = Path(__file__).resolve().parent
PREFIXES = ["Compiler/LINUX/", "Compiler/COMMON/", "Compiler/WINDOWS/sh-elf/include/",
            "jo_engine/", "Documentation/", "tools/", "Samples/demo - minimal/", "Samples/demo - filesystem/"]
EXACT = {"AGENTS.md", "README.md", "LICENSE", "FAQ.TXT"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, default=ROOT.parent / "project_sources/03-joengine-2026.7-1-.zip")
    parser.add_argument("--appimage", type=Path, default=ROOT.parent / "project_sources/01-Mednafen_Emulator-1.32.1-anylinux-x86_64-1-.AppImage")
    args = parser.parse_args()
    digest = hashlib.sha256(args.archive.read_bytes()).hexdigest()
    if digest != "f3e6de2bb77660daa87d77068de1f6335a96b367373b8c76a302d1b371b46532":
        raise SystemExit("SDK differs from audited input; inspect it before updating this recipe")
    selected = []
    with zipfile.ZipFile(args.archive) as z:
        for item in z.infolist():
            prefix = "joengine-2026.7/"
            if not item.filename.startswith(prefix):
                continue
            relative = item.filename[len(prefix):]
            if relative not in EXACT and not any(relative.startswith(p) for p in PREFIXES):
                continue
            target = (ROOT / "sdk" / item.filename).resolve()
            if not target.is_relative_to((ROOT / "sdk").resolve()):
                raise ValueError("Unsafe ZIP path")
            if item.is_dir():
                target.mkdir(parents=True, exist_ok=True)
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            data = z.read(item)
            target.write_bytes(data)
            mode = (item.external_attr >> 16) & 0o777
            if mode:
                target.chmod(mode)
            selected.append({"path": item.filename, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()})
    (ROOT / "sdk_inventory.json").write_text(json.dumps({"archive_sha256": digest,
        "selected_files": len(selected), "files": selected}, indent=2) + "\n")
    appdir = ROOT / "mednafen"
    appdir.mkdir(exist_ok=True)
    app = appdir / "mednafen.AppImage"
    shutil.copyfile(args.appimage, app)
    app.chmod(0o755)
    subprocess.run([str(app), "--appimage-extract"], cwd=appdir, check=True)
    (ROOT / "bin/mkisofs").chmod(0o755)
    print(f"Prepared {len(selected)} SDK files and extracted Mednafen")


if __name__ == "__main__":
    main()
