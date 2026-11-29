#!/usr/bin/env python3
"""Refresh source SHA-256 records from tracked files after a reviewed change.

Use --initial-tree only while preparing a clean source-only export before its
first commit. Normal use reads git ls-files, excluding generated/untracked data.
"""
from pathlib import Path
import argparse
import hashlib
import json
import subprocess

ROOT = Path(__file__).resolve().parents[1]
DEST = "docs/source_manifest.json"


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--initial-tree", action="store_true")
    args = p.parse_args()
    if args.initial_tree:
        names = [x.relative_to(ROOT).as_posix() for x in ROOT.rglob("*")
                 if x.is_file() and ".git" not in x.relative_to(ROOT).parts
                 and "__pycache__" not in x.relative_to(ROOT).parts]
    else:
        names = subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT).decode().split("\0")
    records = []
    for name in sorted(set(names) - {"", DEST}):
        path = ROOT / name
        if path.is_symlink() or not path.resolve().is_relative_to(ROOT):
            raise ValueError(f"Unexpected symlink/path: {name}")
        data = path.read_bytes()
        if b"\0" in data:
            raise ValueError(f"This manifest is for the source-only tree: {name}")
        data.decode("utf-8")
        records.append({"path": name, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()})
    output = {"schema": 1, "scope": "Source and text evidence checkpoint; excludes this self-referential manifest",
              "files": records, "file_count": len(records), "bytes": sum(x["bytes"] for x in records)}
    (ROOT / DEST).write_text(json.dumps(output, indent=2) + "\n")
    print(json.dumps({"manifest": DEST, "files": len(records), "bytes": output["bytes"]}))


if __name__ == "__main__":
    main()
