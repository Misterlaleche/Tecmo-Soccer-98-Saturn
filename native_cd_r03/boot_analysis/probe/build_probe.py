#!/usr/bin/env python3
"""Rebuild this probe with isolated SDK objects; writes only in this directory."""
from pathlib import Path
import argparse
import os
import shutil
import subprocess
import sys

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]


def run(command,log):
    print("Running",Path(command[0]).name,flush=True)
    p=subprocess.run([str(x) for x in command],cwd=HERE,stdout=log,stderr=subprocess.STDOUT)
    if p.returncode: raise SystemExit(f"Command failed ({p.returncode}); see {log.name}")


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--sdk",type=Path,default=ROOT/"cd_environment/sdk/joengine-2026.7")
    ap.add_argument("--epr",type=Path,default=ROOT/"intake_r02/recovered/epr20819.24")
    ap.add_argument("--prepare-only",action="store_true")
    args=ap.parse_args();sdk=args.sdk.resolve()
    build=HERE/"build";build.mkdir(exist_ok=True)
    gcc=sdk/"Compiler/LINUX/bin/sh-none-elf-gcc-8.2.0"
    objcopy=sdk/"Compiler/LINUX/bin/sh-none-elf-objcopy"
    with (build/"compile.log").open("w") as log:
        run([gcc,"-m2","-mb","-c","transition.s","-o","build/transition.o"],log)
        run([gcc,"-m2","-mb","-nostdlib","-Wl,-T,transition.ld,-Map,build/transition.map","build/transition.o","-o","build/transition.elf"],log)
        run([objcopy,"-O","binary","build/transition.elf","build/transition.bin"],log)
        run([sys.executable,"prepare_payload.py","--epr",args.epr.resolve()],log)
        if not args.prepare_only:
            local_engine=build/"sdk/jo_engine"
            if not local_engine.exists():
                shutil.copytree(sdk/"jo_engine",local_engine,
                                ignore=shutil.ignore_patterns("*.o","jo_options.txt","__pycache__"))
            run(["make","-j2","all",f"JO_SDK_DIR={sdk}",f"JO_ENGINE_SRC_DIR={local_engine}",
                 f"COMPILER_DIR={sdk/'Compiler'}",f"MKISOFS={ROOT/'cd_environment/bin/mkisofs'}"],log)
    print("Prepared" if args.prepare_only else "Built",HERE/("payload_manifest.json" if args.prepare_only else "game.cue"))


if __name__=="__main__":main()
