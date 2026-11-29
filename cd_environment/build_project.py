#!/usr/bin/env python3
"""Build an existing Jo Engine project with the prepared SDK and CD tools.

The project owns its source and makefile. A lock protects shared SDK object files.
All make options after the project argument are passed through unchanged.
"""
from pathlib import Path
import fcntl
import os
import subprocess
import sys

ROOT = Path(__file__).resolve().parent


def main():
    if len(sys.argv) < 2:
        raise SystemExit("Usage: build_project.py PROJECT_DIR [make options or targets]")
    project = Path(sys.argv[1]).resolve()
    sdk = Path(os.environ.get("JO_SDK_DIR", ROOT / "sdk/joengine-2026.7")).resolve()
    if not (project / "makefile").exists() or not (sdk / "Compiler/COMMON/jo_engine_makefile").exists():
        raise SystemExit("Missing project makefile or prepared SDK")
    command = ["make", "-C", str(project), "-j4", "all",
               f"JO_ENGINE_SRC_DIR={sdk / 'jo_engine'}", f"COMPILER_DIR={sdk / 'Compiler'}",
               f"MKISOFS={ROOT / 'bin/mkisofs'}", *sys.argv[2:]]
    with (sdk / ".build.lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        raise SystemExit(subprocess.call(command))


if __name__ == "__main__":
    main()
