#!/usr/bin/env python3
"""Measure the existing full timing service; retain the production RAM ASSERT.

An oversized link is expected to fail. Its map measures the deficit without
creating a bootable image or relaxing the production memory boundary.
"""
from pathlib import Path
import hashlib
import json
import re
import subprocess

HERE = Path(__file__).resolve().parent
ORIGINAL = HERE.parents[1]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    source = json.loads((ORIGINAL / "build_report.json").read_text())
    manifest = json.loads((ORIGINAL / "payload_manifest.json").read_text())
    compile = next(command for command in source["commands"]
                   if "-c" in command and str(ORIGINAL / "kernel.c") in command)
    link = next(command for command in source["commands"]
                if "-nostdlib" in command and command[-1] == str(ORIGINAL / "build/kernel.elf"))
    build = HERE / "build"; build.mkdir(exist_ok=True)
    frozen = {name:sha(ORIGINAL/name) for name in ["game.bin","build/kernel.bin","payload_manifest.json"]}
    compile = [argument.replace(str(ORIGINAL / "kernel.c"), str(HERE / "kernel.c"))
               .replace(str(ORIGINAL / "build/kernel.o"), str(build / "kernel.o")) for argument in compile]
    compile.insert(compile.index("-c"), "-I" + str(ORIGINAL))
    replacements = {str(ORIGINAL / "build/kernel.o"):str(build / "kernel.o"),
        str(ORIGINAL / "build/kernel.elf"):str(build / "kernel.elf"),
        "-Wl,-T," + str(ORIGINAL / "kernel.ld"):"-Wl,-T," + str(HERE / "kernel.ld"),
        "-Wl,-Map," + str(ORIGINAL / "build/kernel.map"):"-Wl,-Map," + str(build / "kernel.map")}
    link = [replacements.get(argument,argument) for argument in link]
    with (HERE / "measurement.log").open("w") as log:
        compiled = subprocess.run(compile,cwd=HERE,stdout=log,stderr=subprocess.STDOUT)
        if compiled.returncode:
            raise RuntimeError("Prototype compilation failed; see measurement.log")
        linked = subprocess.run(link,cwd=HERE,stdout=log,stderr=subprocess.STDOUT)
    text = (build / "kernel.map").read_text()
    end = int(re.search(r"^\s*(0x[0-9a-f]+)\s+_kernel_end\s*=",text,re.M).group(1),16)
    log_text = (HERE / "measurement.log").read_text()
    fit = end <= 0x06003d00
    assert (linked.returncode == 0) == fit
    assert fit or "Resident code/data/scratch overlaps private STV window" in log_text
    sizes = {}
    for label in ["full_timing_service","twc_backup_timing","add_stat","twc_timing_begin"]:
        match = re.search(r"^\s*\.text\."+label+r"\s*\n?\s*(0x[0-9a-f]+)\s+(0x[0-9a-f]+)",text,re.M)
        sizes[label] = {"address":match.group(1),"bytes":int(match.group(2),16)} if match else None
    assert frozen == {name:sha(ORIGINAL/name) for name in frozen}
    result = dict(schema=1, measured=True, fits_existing_reservation=fit,
        link_exit_code=linked.returncode, reservation_assert_retained=True,
        emulator_execution=False, image_generated=False,
        resident_end=f"0x{end:08x}", incremental_resident_bytes=end-manifest["kernel_symbols"]["_kernel_end"]["address"],
        exceeds_reservation_by=max(0,end-0x06003d00), functions=sizes,
        supported_commands=[0,1,16,17,32,33],
        includes_record_start_statistics=False,
        frozen_inputs_unchanged=True, frozen_input_hashes=frozen,
        commands=[compile,link], source_sha256=sha(HERE / "kernel.c"))
    (HERE / "measurement.json").write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps({key:value for key,value in result.items() if key not in ["commands","frozen_input_hashes"]},indent=2))


if __name__ == "__main__":
    main()
