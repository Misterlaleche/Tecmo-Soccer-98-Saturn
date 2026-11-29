#!/usr/bin/env python3
"""Isolated shared-wait link using the frozen START build's other objects."""
from pathlib import Path
import argparse
import hashlib
import importlib.util
import json
import subprocess

HERE = Path(__file__).resolve().parent
ORIGINAL = HERE.parents[1]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--share-get32", action="store_true")
    parser.add_argument("--timing-begin", action="store_true")
    args = parser.parse_args()
    report = json.loads((ORIGINAL / "build_report.json").read_text())
    compile = next(command for command in report["commands"]
                   if "-c" in command and str(ORIGINAL / "kernel.c") in command)
    cc, flags = compile[0], compile[1:compile.index("-c")]
    flags += ["-I" + str(HERE / "common"), "-I" + str(ORIGINAL / "handoff"),
              "-I" + str(ORIGINAL), f"-DTWC_TIMING_BEGIN={int(args.timing_begin)}"]
    link = next(command for command in report["commands"]
                if "-nostdlib" in command and command[-1] == str(ORIGINAL / "build/kernel.elf"))
    build = HERE / ("build_timing_begin" if args.timing_begin else
                    ("build_shared_get32" if args.share_get32 else "build"))
    build.mkdir(exist_ok=True)
    frozen = {name: sha(ORIGINAL / name)
              for name in ["game.bin", "build/kernel.bin", "payload_manifest.json"]}
    commands = []
    with (HERE / "measure.log").open("w") as log:
        def run(command):
            command = [str(arg) for arg in command]
            commands.append(command)
            log.write("COMMAND " + repr(command) + "\n"); log.flush()
            subprocess.run(command, cwd=HERE, stdout=log, stderr=subprocess.STDOUT, check=True)
        replacements = {}
        sources = [("handoff/twc_retail_handoff.c", "handoff_twc_retail_handoff.o"),
                   ("adapters/twc_game_adapters.c", "adapters_twc_game_adapters.o"),
                   ("common/twc_smpc.c", "common_twc_smpc.o")]
        if args.share_get32:
            sources += [("input/twc_native_input.c", "input_twc_native_input.o"),
                        ("input/twc_stv_bridge.c", "input_twc_stv_bridge.o"),
                        ("common/twc_be.c", "common_twc_be.o")]
        if args.timing_begin:
            sources += [("kernel.c", "kernel.o"),
                        ("timing_begin/twc_timing_begin.c", "twc_timing_begin.o")]
        for source, object_name in sources:
            target = build / object_name
            run([cc, *flags, "-c", HERE / source, "-o", target])
            replacements[str(ORIGINAL / "build" / object_name)] = str(target)
        replacements["-Wl,-T," + str(ORIGINAL / "kernel.ld")] = "-Wl,-T," + str(HERE / "kernel.ld")
        replacements["-Wl,-Map," + str(ORIGINAL / "build/kernel.map")] = "-Wl,-Map," + str(build / "kernel.map")
        replacements[str(ORIGINAL / "build/kernel.elf")] = str(build / "kernel.elf")
        link = [replacements.get(argument, argument) for argument in link]
        link.insert(link.index("-o"), str(build / "common_twc_smpc.o"))
        if args.share_get32:
            link.insert(link.index("-o"), str(build / "common_twc_be.o"))
        if args.timing_begin:
            link.insert(link.index("-o"), str(build / "twc_timing_begin.o"))
        run(link)
        run([Path(cc).with_name("sh-none-elf-objcopy"), "-O", "binary", build / "kernel.elf", build / "kernel.bin"])
    spec = importlib.util.spec_from_file_location("twc_prepare", ORIGINAL / "prepare_payload.py")
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    symbols = module.elf_symbols(build / "kernel.elf")
    original = json.loads((ORIGINAL / "payload_manifest.json").read_text())
    code = (build / "kernel.bin").read_bytes()
    wait = symbols["_twc_wait_smpc"]
    wait_bytes = code[wait["address"]-0x06000d00:wait["address"]-0x06000d00+wait["bytes"]]
    assert sha(ORIGINAL / "game.bin") == frozen["game.bin"]
    assert frozen == {name:sha(ORIGINAL/name) for name in frozen}
    assert not subprocess.check_output(["nm", "-u", str(build / "kernel.elf")], text=True).strip()
    result = dict(schema=1, passed=True, emulator_execution=False,
        shared_get32=args.share_get32,
        timing_begin=args.timing_begin,
        initialized_bytes=len(code), resident_end=f"0x{symbols['_kernel_end']['address']:08x}",
        margin_bytes=0x06003d00-symbols["_kernel_end"]["address"],
        recovered_bytes=original["kernel_symbols"]["_kernel_end"]["address"]-symbols["_kernel_end"]["address"],
        shared_wait_bytes=wait["bytes"], shared_wait_sha256=hashlib.sha256(wait_bytes).hexdigest(),
        shared_wait_identical_to_original=hashlib.sha256(wait_bytes).hexdigest()=="70235aa893b50db162cf18c3affee1130a54ec35fec2e18828b614de4b622c41",
        caller_bytes={name:dict(before=original["kernel_symbols"][name]["bytes"], after=symbols[name]["bytes"])
                      for name in ["_twc_retail_handoff_reset", "_twc_sound_port_command"]},
        frozen_inputs_unchanged=True, frozen_input_hashes=frozen, commands=commands)
    assert result["shared_wait_identical_to_original"]
    if args.share_get32:
        result["shared_get32_bytes"] = symbols["_twc_read_be32"]["bytes"]
    if args.timing_begin:
        result["timing_begin_bytes"] = symbols["_twc_timing_begin"]["bytes"]
        assert symbols["_twc_timing_clock"]["address"] == symbols["_twc_native_frame_state"]["address"] + 36
        assert symbols["_twc_timing_backup_error"]["address"] == symbols["_twc_native_backup_state"]["address"] + 548
        result["timing_aliases_match_existing_state"] = True
    output = ("timing_begin_measurement.json" if args.timing_begin else
              ("shared_wait_get32_measurement.json" if args.share_get32 else "shared_wait_measurement.json"))
    (HERE / output).write_text(json.dumps(result, indent=2)+"\n")
    print(json.dumps({key:value for key,value in result.items() if key not in ["commands","frozen_input_hashes"]},indent=2))


if __name__ == "__main__":
    main()
