#!/usr/bin/env python3
"""Recheck a relocated v8 companion without modifying its historical evidence.

The archive must first be extracted into a new directory. Source code is
recovered from its pinned Git commit, not duplicated in the binary companion.
This checks every member against MANIFEST.json, then invokes that source
verifier on a temporary copy of each included valid capture. No emulation.
"""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


def sha(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for part in iter(lambda: f.read(1024 * 1024), b""):
            h.update(part)
    return h.hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive_root", type=Path)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    root = args.archive_root.resolve()
    if args.output.exists():
        raise ValueError("Use a new output file; historical reports are immutable")
    manifest = json.loads((root / "MANIFEST.json").read_text())
    repo = args.repo.resolve()
    commit = subprocess.check_output(["git", "-C", str(repo), "rev-parse", "HEAD"], text=True).strip()
    tree = subprocess.check_output(["git", "-C", str(repo), "rev-parse", "HEAD^{tree}"], text=True).strip()
    if commit != manifest["source_commit"] or tree != manifest["source_tree"]:
        raise ValueError("Check out the exact source commit recorded in MANIFEST.json")
    if subprocess.run(["git", "-C", str(repo), "diff", "--quiet", "HEAD", "--"]).returncode:
        raise ValueError("Source checkout has tracked modifications")
    checked = []
    names = set()
    for item in manifest["files"]:
        name = item["path"]
        path = root / name
        if name in names or path.is_symlink() or not path.resolve().is_relative_to(root):
            raise ValueError("Duplicate, symbolic or unsafe archive path: " + name)
        names.add(name)
        if not path.is_file() or path.stat().st_size != item["bytes"] or sha(path) != item["sha256"]:
            raise ValueError("Archive member identity mismatch: " + name)
        checked.append(name)
    actual = {p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}
    if actual != names | {"MANIFEST.json"}:
        raise ValueError("Unlisted or missing archive files")
    build = root / "work/build_c"
    index = json.loads((root / "work/capture_index.json").read_text())
    compiled_sources = json.loads((build / "source_snapshot.json").read_text())
    for item in compiled_sources:
        path = repo / item["path"]
        if path.is_symlink() or not path.resolve().is_relative_to(repo) or sha(path) != item["sha256"]:
            raise ValueError("Compiled source differs from frozen C: " + item["path"])
    results = []
    for item in index["captures"]:
        if not item["included_in_verified_results"]:
            continue
        capture = root / "work" / item["path"]
        saved = capture / item["state_relative_path"]
        if sha(saved) != item["state_sha256"]:
            raise ValueError("Capture index differs from archive: " + item["path"])
        with tempfile.TemporaryDirectory(prefix="twc_v8_reverify_") as temporary:
            run = Path(temporary)
            (run / "emulator_state/mcs").mkdir(parents=True)
            shutil.copyfile(capture / "run.json", run / "run.json")
            shutil.copyfile(saved, run / "emulator_state/mcs" / saved.name)
            command = [sys.executable, "-B", str(repo / "native_cd_r03/tools/inspect_original.py"),
                       str(run), "--build-dir", str(build)]
            done = subprocess.run(command, capture_output=True, text=True)
            if done.returncode:
                raise RuntimeError(item["path"] + ": " + done.stdout + done.stderr)
            report = json.loads((run / "independent_validation.json").read_text())
            results.append({"path": item["path"], "state_sha256": item["state_sha256"],
                            "passed": report["passed"], "checks": len(report["checks"])})
    output = {"schema": 1, "passed": all(r["passed"] for r in results) and bool(results),
              "scope": "Relocated archive/member identities and existing emulator-state integrity; no new execution",
              "archive_root": str(root), "manifest_sha256": sha(root / "MANIFEST.json"),
              "source_commit": commit, "source_tree": tree,
              "compiled_source_files_verified": len(compiled_sources),
              "verified_member_files": len(checked), "verified_captures": len(results),
              "captures": results}
    args.output.write_text(json.dumps(output, indent=2) + "\n")
    print(json.dumps({k: v for k, v in output.items() if k != "captures"}))


if __name__ == "__main__":
    main()
