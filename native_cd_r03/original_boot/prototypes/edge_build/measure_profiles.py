#!/usr/bin/env python3
"""Link isolated trap-layout profiles using the frozen build's component objects.

No original source, disc, manifest or build object is written by this recipe.
"""
from pathlib import Path
import hashlib
import importlib.util
import json
import struct
import subprocess

HERE = Path(__file__).resolve().parent
ORIGINAL = HERE.parents[1]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    old = json.loads((ORIGINAL / "build_report.json").read_text())
    compile_command = next(command for command in old["commands"]
                           if "-c" in command and str(ORIGINAL / "kernel.c") in command)
    cc = compile_command[0]
    flags = [arg for arg in compile_command[1:compile_command.index("-c")]
             if not arg.startswith("-DTWC_")]
    flags += ["-I" + str(ORIGINAL)]
    objcopy = str(Path(cc).with_name("sh-none-elf-objcopy"))
    spec = importlib.util.spec_from_file_location("prototype_payload", HERE / "prepare_payload.py")
    payload = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(payload)
    profiles = [
        ("default", 0, 0, 0, 0, 0, 0, 0),
        ("reset_only", 1, 0, 0, 0, 0, 0, 0),
        ("reset_config", 1, 1, 0, 0, 0, 0, 0),
        ("native_input", 1, 1, 1, 0, 1, 0, 0),
        ("native_backup", 1, 1, 1, 1, 1, 0, 0),
        ("rtc_io_rebase", 1, 1, 1, 1, 1, 1, 1),
    ]
    commands, results = [], []
    build = HERE / "build"
    build.mkdir(exist_ok=True)
    frozen_names = ["game.bin", "build/kernel.bin", "payload_manifest.json"]
    frozen = {name: sha(ORIGINAL / name) for name in frozen_names}
    frozen_manifest = json.loads((ORIGINAL / "payload_manifest.json").read_text())
    frozen_kernel = (ORIGINAL / "build/kernel.bin").read_bytes()
    old_reporter = frozen_manifest["kernel_symbols"]["_twc_service_stubs_end"]["address"] - 0x06000d00
    old_reporter_bytes = frozen_kernel[old_reporter:old_reporter + 92]
    log = (HERE / "measure.log").open("w")

    def run(command):
        command = [str(arg) for arg in command]
        commands.append(command)
        log.write("COMMAND " + repr(command) + "\n")
        log.flush()
        subprocess.run(command, cwd=HERE, stdout=log, stderr=subprocess.STDOUT, check=True)

    try:
        run([cc, "-m2", "-mb", "-c", HERE / "trap_stubs.s", "-o", build / "trap_stubs.o"])
        for name, reset, config, native, backup, adapters, compact, rtc in profiles:
            destination = build / name
            destination.mkdir(exist_ok=True)
            defines = dict(ENABLE_RETAIL_HANDOFF=reset, ENABLE_CONFIG634=config,
                ENABLE_NATIVE_INPUT=native, ENABLE_NATIVE_BACKUP=backup,
                COMPACT_DIAGNOSTICS=compact, RTC_IO_REBASE=rtc, NATIVE_REGION_WORD=0x4000)
            run([cc, *flags, *(f"-DTWC_{key}={value}" for key, value in defines.items()),
                 "-c", HERE / "kernel.c", "-o", destination / "kernel.o"])
            objects = [destination / "kernel.o", build / "trap_stubs.o"]
            components = ["backend_twc_cd_reader", "backend_twc_cd_hw", "handoff_twc_retail_handoff",
                          "services_twc_stv_leaves", "services_twc_stv_config"]
            if adapters:
                components += ["adapters_twc_game_adapters", "adapters_twc_sound_port"]
            if native:
                components += ["input_twc_native_input", "input_twc_stv_bridge", "input_twc_pad",
                               "input_twc_pad_hw", "input_twc_pad_cpu", "input_twc_stv_clock"]
            if backup:
                components += ["backup_twc_native_backup"]
            if rtc:
                components += ["rtc_twc_rtc_guard"]
            objects += [ORIGINAL / "build" / (component + ".o") for component in components]
            elf, binary = destination / "kernel.elf", destination / "kernel.bin"
            run([cc, "-m2", "-mb", "-nostdlib", "-Wl,--gc-sections",
                 "-Wl,-T," + str(HERE / "kernel.ld"),
                 "-Wl,-Map," + str(destination / "kernel.map"), *objects, "-o", elf])
            run([objcopy, "-O", "binary", elf, binary])
            symbols = payload.elf_symbols(elf)
            expected = {0x30, 0x88}
            if not reset:
                expected.add(0x28)
            if not config:
                expected.add(0x34)
            if not native:
                expected.update((0x10, 0x64))
            if not backup:
                expected.update((0x3c, 0x40, 0x44, 0x74))
            retained = sorted(int(symbol.rsplit("_", 1)[1], 16) - 0x600
                              for symbol in symbols if symbol.startswith("_twc_trap_"))
            assert retained == sorted(expected), (name, retained, expected)
            data = binary.read_bytes()
            reporter = symbols["_twc_service_trap"]
            reporter_offset = reporter["address"] - 0x06000d00
            reporter_bytes = data[reporter_offset:reporter_offset + 92]
            assert reporter["bytes"] == 92
            assert reporter_bytes[:-8] == old_reporter_bytes[:-8]
            assert reporter_bytes[-4:] == old_reporter_bytes[-4:]
            assert int.from_bytes(reporter_bytes[-8:-4], "big") == symbols["_twc_kernel_report"]["address"]
            layout, inventory = payload.trap_inventory(symbols, data)
            assert layout == "named_gc" and len(inventory) == len(expected)
            branches = []
            for slot in retained:
                label = f"_twc_trap_{0x600 + slot:03x}"
                address = symbols[label]["address"]
                words = struct.unpack_from(">4H", data, address - 0x06000d00)
                displacement = words[2] & 0xfff
                if displacement & 0x800:
                    displacement -= 0x1000
                target = address + 8 + displacement * 2
                assert symbols[label]["bytes"] == 8
                assert words[0] == 0x2f06 and words[1] == 0xe000 | (slot >> 2)
                assert words[2] >> 12 == 0xa and words[3] == 9
                assert target == reporter["address"]
                branches.append(dict(slot=f"{0x600 + slot:03x}", address=address,
                                     branch_target=target, encoded_words=list(words)))
            undefined = subprocess.check_output(["nm", "-u", str(elf)], text=True)
            assert not undefined.strip(), undefined
            end = symbols["_kernel_end"]["address"]
            results.append(dict(profile=name, flags=defines, initialized_bytes=len(data),
                resident_end=f"0x{end:08x}", remaining_bytes=0x06003d00-end,
                retained_trap_count=len(retained), retained_stubs=branches,
                reporter_bytes=reporter["bytes"], binary_sha256=sha(binary),
                reporter_instructions_match_frozen=True,
                no_undefined_symbols=True, report_bytes=symbols["_twc_kernel_report"]["bytes"]))
    finally:
        log.close()
    assert frozen == {name: sha(ORIGINAL / name) for name in frozen_names}
    report = dict(schema=1, purpose=__doc__, compiled_and_linked=True,
        emulator_execution=False, frozen_inputs_unchanged=True, frozen_input_hashes=frozen,
        source_hashes={name:sha(HERE/name) for name in ["kernel.c","kernel.h","kernel.ld","trap_stubs.s"]},
        profiles=results, commands=commands)
    (HERE / "measurement.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({"profiles": results, "frozen_inputs_unchanged": True}, indent=2))


if __name__ == "__main__":
    main()
