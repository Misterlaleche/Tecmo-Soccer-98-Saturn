#!/usr/bin/env python3
"""Build and verify the freestanding native leaf contract, without a disc."""
import argparse
import subprocess
from pathlib import Path


def main():
    here = Path(__file__).resolve().parent
    workspace = here.parents[2]
    ap = argparse.ArgumentParser()
    ap.add_argument("--sdk", type=Path, default=workspace / "cd_environment/sdk/joengine-2026.7")
    ap.add_argument("--bios", type=Path, default=workspace / "native_cd_r03/private_stv_reference/epr-20091.ic8")
    ap.add_argument("--config", action="store_true", help="build/check optional slot634 instead")
    args = ap.parse_args()
    gcc = args.sdk / "Compiler/LINUX/bin/sh-none-elf-gcc-8.2.0"
    bindir = args.sdk / "Compiler/LINUX/sh-none-elf/bin"
    build = here / "build"
    build.mkdir(exist_ok=True)
    stem = "config" if args.config else "leaf"
    source = "twc_stv_config" if args.config else "twc_stv_leaves"
    obj, elf = build / (source + ".o"), build / (stem + "_contract.elf")
    common = [str(gcc), "-B" + str(bindir) + "/", "-m2", "-mb"]
    subprocess.run(common + ["-c", str(here / (source + ".s")), "-o", str(obj)], check=True)
    subprocess.run(common + ["-nostdlib", "-Wl,-T," + str(here / (stem + "_contract.ld")),
                             "-Wl,-Map," + str(build / (stem + "_contract.map")), str(obj), "-o", str(elf)], check=True)
    with (build / ("config_readelf.txt" if args.config else "readelf.txt")).open("w") as out:
        subprocess.run(["readelf", "-aW", str(elf)], stdout=out, check=True)
    test = "test_config_contract.py" if args.config else "test_contract.py"
    report = "config_verification.json" if args.config else "verification.json"
    subprocess.run(["python", str(here / test), "--bios", str(args.bios),
                    "--elf", str(elf), "--report", str(here / report)], check=True)


if __name__ == "__main__":
    main()
