#!/usr/bin/env python3
"""Build the separate resident bridge and Jo bootstrap, defaulting628 to a trap."""
from pathlib import Path
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PREPARED_STREAM_FILES = ("build/STREAMS.BIN", "build/streams_generated.h", "build/streams.json")


def artifact_identity(name, data):
    return {"name": name, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def prepared_stream_identities(project):
    return [artifact_identity(name, (project / name).read_bytes()) for name in PREPARED_STREAM_FILES]


def record_packed_assets(project):
    """Publish mastered bytes only after checking the complete raw/packed map."""
    path = project / "payload_manifest.json"
    report = json.loads(path.read_text())
    manifest_bytes = (project / "build/packed_assets.json").read_bytes()
    packed = json.loads(manifest_bytes)
    resources = report["resources"]
    rows = packed["assets"]
    by_name = {row["name"]:row for row in rows}
    pack_format = packed["format"]
    if (pack_format not in ("TWZ1", "TWZ1/TWZ2") or not packed["round_trip_verified"]
            or len(resources) != 234 or len(rows) != 234 or len(by_name) != 234
            or {row["name"] for row in resources} != set(by_name)):
        raise ValueError("Packed resource inventory differs from the prepared catalog")
    for item in resources:
        name = item["name"]
        if not re.fullmatch(r"[A-Z0-9_]{1,8}\.[A-Z0-9_]{1,3}",name):
            raise ValueError("Packed resource inventory contains an invalid name")
        row = by_name[name]
        if (item["bytes"] != row["original_bytes"] or item["sha256"] != row["original_sha256"]):
            raise ValueError("Packed logical identity differs from prepared resource: " + name)
        data = (project / "cd" / name).read_bytes()
        if len(data) != row["stored_bytes"] or hashlib.sha256(data).hexdigest() != row["stored_sha256"]:
            raise ValueError("Packed stored identity differs from CD bytes: " + name)
        encoded = row["encoded"]
        if pack_format == "TWZ1":
            encoding = row.get("encoding", "TWZ1" if encoded else "raw")
            allowed = ("TWZ1",) if encoded else ("raw",)
        else:
            encoding = row.get("encoding")
            allowed = ("TWZ1", "TWZ2") if encoded else ("raw",)
        if encoding not in allowed:
            raise ValueError("Invalid resource encoding: " + name)
        if encoded and (len(data) < 20 or data[-20:-16] != encoding.encode("ascii")
                        or int.from_bytes(data[-16:-12], "big") != item["bytes"]
                        or data[-4:].hex() != row["original_fnv1a32"]):
            raise ValueError("Packed resource footer differs from logical identity: " + name)
        if (row["iso_version"] != (2 if encoded else 1)
                or (not 0 < len(data) < item["bytes"] if encoded else
                    (len(data) != item["bytes"] or row["stored_sha256"] != item["sha256"]))):
            raise ValueError("Packed stored resource violates exact-write policy: " + name)
        item.update(logical_bytes=item["bytes"], logical_sha256=item["sha256"],
                    logical_fnv1a32=row["original_fnv1a32"],
                    bytes=row["stored_bytes"], sha256=row["stored_sha256"],
                    encoding=encoding, iso_version=row["iso_version"])
    report["console_cd_compression_enabled"] = True
    report["packed_assets"] = {"format":pack_format, "manifest":"build/packed_assets.json",
                               "manifest_sha256":hashlib.sha256(manifest_bytes).hexdigest(),
                               "encoded_count":sum(row["encoded"] for row in rows),
                               "physical_bytes":sum(row["stored_bytes"] for row in rows),
                               "logical_bytes":sum(row["original_bytes"] for row in rows)}
    temporary = path.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(report,indent=2)+"\n")
    temporary.replace(path)


def check_verified_boot_transport(project, verification):
    """Tie both program identities to the file bytes extracted from this ISO."""
    payload = json.loads((project / "payload_manifest.json").read_text())
    transport = payload["boot_program_transport"]
    files = {row["iso_path"]: row for row in verification["files"]}
    for kind, name in (("logical", "PROGRAM.BIN"), ("stored", "BOOTPG.BIN")):
        row = files.get("/" + name + ";1")
        identity = (transport[kind + "_bytes"], transport[kind + "_sha256"])
        if (transport[kind + "_name"] != name or not row or not row["matches_source"]
                or identity != (row["bytes"], row["sha256"])):
            raise ValueError("Verified ISO identity differs from boot transport: " + name)
        if kind == "logical" and identity != (payload["copied_bytes"], payload["program_sha256"]):
            raise ValueError("Verified ISO identity differs from prepared PROGRAM.BIN")


def check_verified_stream_transport(project, verification):
    """Bind the ISO bytes and freeze inputs to the installed stream metadata."""
    payload = json.loads((project / "payload_manifest.json").read_bytes())
    entry = payload["stream_transport"]
    names = (*PREPARED_STREAM_FILES, "cd/STREAMS.BIN")
    data = {name: (project / name).read_bytes() for name in names}
    prepared = json.loads(data["build/streams.json"])
    if not entry["final_program_spans_verified"] or any(entry[k] != v for k, v in prepared.items()):
        raise ValueError("Installed stream receipt differs from mastering inputs")
    expected = {
        "build/STREAMS.BIN": entry["stored_sha256"],
        "build/streams_generated.h": entry["header_sha256"],
        "build/streams.json": entry["manifest_sha256"],
        "cd/STREAMS.BIN": entry["stored_sha256"],
    }
    checked = []
    for name in names:
        row = artifact_identity(name, data[name])
        if row["sha256"] != expected[name] or (name.endswith(".BIN") and row["bytes"] != entry["stored_bytes"]):
            raise ValueError("Stream artifact differs from installed receipt: " + name)
        checked.append(row)
    rows = [r for r in verification["files"] if r["iso_path"] == "/STREAMS.BIN;1"]
    if (len(rows) != 1 or not rows[0]["matches_source"]
            or (rows[0]["bytes"], rows[0]["sha256"]) != (entry["stored_bytes"], entry["stored_sha256"])):
        raise ValueError("Verified ISO identity differs from STREAMS.BIN")
    return checked


def parse_args(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--retail-handoff", action="store_true", help="bind derived628 reset shim; an explicit experiment")
    ap.add_argument("--config634", action="store_true", help="bind exact634 copy leaf with explicit unseeded zero state")
    ap.add_argument("--game-adapters", action="store_true", help="enable the two native table readers and Saturn sound-port bridge")
    ap.add_argument("--native-input", action="store_true", help="bind610/664, initialize fresh slot0 and enable634")
    ap.add_argument("--native-backup", action="store_true", help="bind bounded volatile63c/644/674 backup and640 native clock")
    ap.add_argument("--rtc-guard-trace", action="store_true", help="diagnostic: stop at original RTC rejection before slave clear submission")
    ap.add_argument("--rtc-io-rebase", action="store_true", help="checked new RTC guard observation after successful synchronous file I/O")
    ap.add_argument("--compact-diagnostics", action="store_true", help="one file-log record and no leaf-call counters")
    ap.add_argument("--start-edge-latch", action="store_true", help="retain native START press edges until the original input snapshot consumes them")
    ap.add_argument("--action-edge-latch", action="store_true", help="extend --start-edge-latch to A/B/C/START for both players; report v5")
    ap.add_argument("--timing-begin", action="store_true", help="bind guarded688 timestamp commands00/10/11; retain a trap for other commands")
    ap.add_argument("--timing-full", action="store_true", help="bind verified688 timestamp/accounting commands00/01/10/11/20/21")
    ap.add_argument("--transient-boot", action="store_true", help="move one-shot initialization into the checked TRANSFER page; keep the resident entry")
    ap.add_argument("--input-before-intback", action="store_true",
                    help="run native610 before SGL submits INTBACK, preserving both VBlank paths")
    ap.add_argument("--console-mode", action="store_true",
                    help="coinless console menu, saved game options, CRT centering and readable attract cards")
    ap.add_argument("--console-cd-compression", action="store_true",
                    help="lossless in-place TWZ1/TWZ2 assets marked by ISO version 2 (requires console mode)")
    ap.add_argument("--console-boot-jolz", action="store_true",
                    help="diagnostic JOLZ bootstrap using BOOTPG.BIN (requires --console-mode and --console-cd-compression)")
    ap.add_argument("--console-kit-cache", action="store_true",
                    help="reuse three verified kits only during the audited selector wait; requires console mode")
    ap.add_argument("--console-audio-reuse", action="store_true",
                    help="verify and reuse the resident SE_06 sample bank; requires the checked kit-cache reader path")
    ap.add_argument("--console-demo-loop", action="store_true",
                    help="repeat the original demo song inside its native sequencer until the demo exits")
    ap.add_argument("--saroo", action="store_true",
                    help="explicit SAROO cart timing and retail internal-BUP profile; requires console mode")
    ap.add_argument("--kernel-only", action="store_true",
                    help="compile/link/export the bridge only; do not prepare or build a disc")
    ap.add_argument("--region-word", type=lambda v: int(v, 0), default=0x4000,
                    help="source-derived native credit policy: default USA ST-V0x4000; recorded in build report")
    ap.add_argument("--epr", type=Path, default=ROOT / "intake_r02/recovered/epr20819.24")
    args = ap.parse_args(argv)
    if args.saroo and not args.console_mode:
        ap.error("--saroo requires --console-mode")
    if args.console_boot_jolz and not (args.console_mode and args.console_cd_compression):
        ap.error("--console-boot-jolz requires --console-mode and --console-cd-compression")
    if args.console_cd_compression and not args.console_mode:
        ap.error("--console-cd-compression requires --console-mode")
    if args.console_kit_cache and not args.console_mode:
        ap.error("--console-kit-cache requires --console-mode")
    if args.console_audio_reuse and not args.console_kit_cache:
        ap.error("--console-audio-reuse requires --console-kit-cache")
    if args.console_demo_loop and not args.console_mode:
        ap.error("--console-demo-loop requires --console-mode")
    if args.console_mode and not all((args.retail_handoff, args.game_adapters,
            args.native_input, args.native_backup, args.rtc_io_rebase,
            args.start_edge_latch, args.action_edge_latch, args.timing_full,
            args.transient_boot, args.input_before_intback)):
        ap.error("--console-mode requires the complete native production profile: "
                 "--retail-handoff --game-adapters --native-input --native-backup "
                 "--rtc-io-rebase --start-edge-latch --action-edge-latch "
                 "--timing-full --transient-boot --input-before-intback")
    if args.timing_full and args.timing_begin:
        ap.error("--timing-full and --timing-begin are mutually exclusive")
    if args.action_edge_latch and not args.start_edge_latch:
        ap.error("--action-edge-latch requires --start-edge-latch")
    if args.rtc_io_rebase:
        args.compact_diagnostics = True
        if not args.native_backup:
            ap.error("--rtc-io-rebase requires the complete --native-backup profile")
    if args.start_edge_latch:
        args.compact_diagnostics = True
        if not args.native_input:
            ap.error("--start-edge-latch requires --native-input")
    if args.native_input and not args.retail_handoff:
        ap.error("--native-input requires --retail-handoff")
    if args.native_backup and not args.native_input:
        ap.error("--native-backup requires --native-input")
    if args.timing_begin and not args.native_backup:
        ap.error("--timing-begin requires --native-backup")
    if args.timing_full and not args.native_backup:
        ap.error("--timing-full requires --native-backup")
    if args.input_before_intback and not args.native_input:
        ap.error("--input-before-intback requires --native-input")
    if not 0 <= args.region_word <= 0xffffffff:
        ap.error("--region-word must be an unsigned32-bit value")
    if args.native_input:
        args.config634 = True
    return args


def main():
    args = parse_args()
    sdk = Path(os.environ.get("JO_SDK_DIR", ROOT / "cd_environment/sdk/joengine-2026.7"))
    cc = sdk / "Compiler/LINUX/bin/sh-none-elf-gcc-8.2.0"
    objcopy = sdk / "Compiler/LINUX/bin/sh-none-elf-objcopy"
    report_path = HERE / "build_report.json"
    verification_path = HERE / "disc_verification.json"
    # No receipt from a previous invocation may authorize a new freeze.
    report_path.unlink(missing_ok=True)
    verification_path.unlink(missing_ok=True)
    completed = False
    stream_artifacts = []
    boot_core_artifacts = []
    build = HERE / "build"
    build.mkdir(exist_ok=True)
    commands = []
    log = (HERE / "build.log").open("w")

    def run(cmd, env=None):
        cmd = [str(c) for c in cmd]
        commands.append(cmd)
        log.write("COMMAND " + repr(cmd) + "\n")
        log.flush()
        subprocess.run(cmd, cwd=HERE, stdout=log, stderr=subprocess.STDOUT, check=True, env=env)

    flags = ["-m2", "-mb", "-Os", "-std=gnu99", "-ffreestanding", "-fno-builtin", "-fno-common", "-fno-pic",
             "-fno-tree-loop-distribute-patterns", "-ffunction-sections", "-fdata-sections", "-fno-unwind-tables",
             "-fno-asynchronous-unwind-tables", "-Wall", "-Wextra", "-Wshadow", "-Werror=incompatible-pointer-types",
             "-I" + str(HERE / "backend"), "-I" + str(HERE / "adapters"),
             "-I" + str(HERE / "input"),
             "-I" + str(HERE / "common"),
             "-I" + str(build),
             f"-DTWC_CONSOLE_MODE={int(args.console_mode)}",
             f"-DTWC_CONSOLE_CD_COMPRESSION={int(args.console_cd_compression)}",
             f"-DTWC_CONSOLE_KIT_CACHE={int(args.console_kit_cache)}",
             f"-DTWC_CONSOLE_AUDIO_REUSE={int(args.console_audio_reuse)}",
             f"-DTWC_TARGET_SAROO={int(args.saroo)}",
             f"-DTWC_ENABLE_RETAIL_HANDOFF={int(args.retail_handoff)}", f"-DTWC_ENABLE_CONFIG634={int(args.config634)}",
             f"-DTWC_ENABLE_NATIVE_INPUT={int(args.native_input)}", f"-DTWC_NATIVE_REGION_WORD={args.region_word}u",
             f"-DTWC_ENABLE_NATIVE_BACKUP={int(args.native_backup)}",
             f"-DTWC_COMPACT_DIAGNOSTICS={int(args.compact_diagnostics)}",
             f"-DTWC_RTC_IO_REBASE={int(args.rtc_io_rebase)}",
             f"-DTWC_START_EDGE_LATCH={int(args.start_edge_latch)}",
             f"-DTWC_ACTION_EDGE_LATCH={int(args.action_edge_latch)}",
             f"-DTWC_TIMING_BEGIN={int(args.timing_begin)}",
             f"-DTWC_TIMING_FULL={int(args.timing_full)}",
             f"-DTWC_TRANSIENT_BOOT={int(args.transient_boot)}"]
    sources = ["kernel.c", "backend/twc_cd_reader.c", "backend/twc_cd_hw.c", "handoff/twc_retail_handoff.c",
               "services/twc_stv_leaves.s", "services/twc_stv_config.s", "trap_stubs.s",
               "common/twc_smpc.c", "common/twc_be.c"]
    if args.game_adapters:
        sources += ["adapters/twc_game_adapters.c", "adapters/twc_sound_port.s"]
    if args.native_input:
        sources += ["input/twc_native_input.c", "input/twc_stv_bridge.c", "input/twc_pad.c",
                    "input/twc_pad_hw.c", "input/twc_pad_cpu.s", "input/twc_stv_clock.c"]
    if args.native_backup:
        sources += ["backup/twc_native_backup.c"]
    if args.rtc_io_rebase:
        sources += ["rtc/twc_rtc_guard.c"]
    if args.timing_begin:
        sources += ["timing_begin/twc_timing_begin.c"]
    if args.console_mode:
        sources += ["console/console_gateway.c", "console/console_crt.c", "console/console_crt_hook.s",
                    "console/console_controls.c", "console/console_controls_tail.s", "console/console_runtime.c"]
    if args.console_cd_compression:
        sources += ["console/lz_codec.c", "console/transport.c", "console/motion_reuse.c"]
    if args.console_kit_cache:
        sources += ["console/kit_cache.c"]
    if args.console_audio_reuse:
        sources += ["console/audio_reuse.c"]
    if args.console_demo_loop:
        sources += ["console/demo_stop.s"]
    objects = []
    try:
        if args.console_cd_compression:
            run([sys.executable, HERE / "console/prepare_streams.py", "prepare", "--project", HERE,
                 "--epr", args.epr])
            compiled_streams = prepared_stream_identities(HERE)
        if args.console_mode:
            from console.build_overlay import build_overlay
            build_overlay(HERE, build, cc, objcopy, flags, run, saroo=args.saroo)
        for source in sources:
            obj = build / (source.replace("/", "_").rsplit(".", 1)[0] + ".o")
            run([cc, *flags, "-c", HERE / source, "-o", obj])
            objects.append(obj)
        if args.start_edge_latch:
            generated = build / "start_edges_generated.s"
            combined = build / "start_edges_combined.s"
            obj = build / "start_edges.o"
            component = "action_edges/twc_action_edges.c" if args.action_edge_latch else "start_edges/twc_start_edges.c"
            run([cc, *flags, "-S", HERE / component, "-o", generated])
            combined.write_text(generated.read_text() + "\n" + (HERE / "start_edges/twc_start_edges_tail.s").read_text())
            run([cc, "-m2", "-mb", "-c", combined, "-o", obj])
            objects.append(obj)
        if args.transient_boot:
            for source in ["transition.s", "entry_stub.s"]:
                obj = build / (source.rsplit(".", 1)[0] + ".o")
                run([cc, "-m2", "-mb", "-c", HERE / source, "-o", obj])
                objects.append(obj)
        linker = HERE / ("kernel_transient.ld" if args.transient_boot else "kernel.ld")
        if args.console_mode:
            linker = build / "kernel_console.ld"
            run([cc, "-E", "-P", "-x", "c", f"-DTWC_CONSOLE_CD_COMPRESSION={int(args.console_cd_compression)}",
                 HERE / "console/kernel_console.ld", "-o", linker])
        run([cc, "-m2", "-mb", "-nostdlib", "-Wl,--gc-sections", "-Wl,-T," + str(linker),
             f"-Wl,--defsym,_twc_target_saroo={int(args.saroo)}",
             "-Wl,-Map," + str(build / "kernel.map"), *objects, "-o", build / "kernel.elf"])
        if args.transient_boot:
            # The single ELF spans low and high RAM. Export each initialized
            # region explicitly; never flatten the sparse address gap.
            run([objcopy, "-O", "binary", "--only-section=.text", "--only-section=.data",
                 build / "kernel.elf", build / "kernel.bin"])
            run([objcopy, "-O", "binary", "--only-section=.transfer",
                 build / "kernel.elf", build / "transition.bin"])
            if args.console_mode:
                run([objcopy, "-O", "binary", "--only-section=.console",
                     build / "kernel.elf", build / "console_resident.bin"])
                run([objcopy, "-O", "binary", "--only-section=.console_aux",
                     build / "kernel.elf", build / "console_aux.bin"])
                run([objcopy, "-O", "binary", "--only-section=.console_runtime",
                     build / "kernel.elf", build / "console_runtime.bin"])
                for section in ("console_fs_init", "console_fs_read", "console_fs_protected"):
                    run([objcopy, "-O", "binary", "--only-section=."+section,
                         build / "kernel.elf", build / (section+".bin")])
                from console.prepare_console import EXTRA_EXPORTS
                for section,_,_ in EXTRA_EXPORTS:
                    run([objcopy, "-O", "binary", "--only-section=."+section,
                         build / "kernel.elf", build / (section+".bin")])
        else:
            run([objcopy, "-O", "binary", build / "kernel.elf", build / "kernel.bin"])
            run([cc, "-m2", "-mb", "-c", HERE / "transition.s", "-o", build / "transition.o"])
            run([cc, "-m2", "-mb", "-nostdlib", "-Wl,-T," + str(HERE / "transition.ld"),
                 build / "transition.o", "-o", build / "transition.elf"])
            run([objcopy, "-O", "binary", build / "transition.elf", build / "transition.bin"])
        if args.kernel_only:
            if args.console_cd_compression:
                stream_artifacts = prepared_stream_identities(HERE)
                if stream_artifacts != compiled_streams:
                    raise ValueError("Prepared streams changed during kernel build")
            completed = True
            return
        run([sys.executable, HERE / "prepare_payload.py", "--epr", args.epr,
             *(["--game-adapters"] if args.game_adapters else []),
             *(["--native-input"] if args.native_input else []),
             *(["--rtc-guard-trace"] if args.rtc_guard_trace else []),
             *(["--rtc-io-rebase"] if args.rtc_io_rebase else []),
             *(["--compact-diagnostics"] if args.compact_diagnostics else []),
             *(["--start-edge-latch"] if args.start_edge_latch else []),
             *(["--action-edge-latch"] if args.action_edge_latch else []),
             *(["--timing-begin"] if args.timing_begin else []),
             *(["--timing-full"] if args.timing_full else []),
             *(["--transient-boot"] if args.transient_boot else []),
             *(["--input-before-intback"] if args.input_before_intback else []),
             *(["--console-kit-cache"] if args.console_kit_cache else []),
             *(["--console-audio-reuse"] if args.console_audio_reuse else []),
             *(["--console-demo-loop"] if args.console_demo_loop else []),
             *(["--saroo"] if args.saroo else []),
             *(["--console-mode"] if args.console_mode else [])])
        run([sys.executable, HERE / "console/boot_program.py", "--project", HERE,
             "--codec", sdk / "Compiler/COMMON/jo_lz.py",
             *(["--jolz"] if args.console_boot_jolz else [])])
        run([sys.executable, HERE / "console/prepare_streams.py",
             "install" if args.console_cd_compression else "raw", "--project", HERE])
        mastering_env = os.environ.copy()
        # A previous packed build must not contaminate a raw comparison build.
        mastering_env.pop("TWC_PACKED_ASSETS", None)
        if args.console_cd_compression:
            packed_report = build / "packed_assets.json"
            run([sys.executable, HERE / "console/pack_assets.py", "--cd-dir", HERE / "cd",
                 "--assets", ROOT / "native_cd_r03/assets/filesystem", "--report", packed_report,
                 *(["--console-demo-loop"] if args.console_demo_loop else [])])
            record_packed_assets(HERE)
            mastering_env["TWC_PACKED_ASSETS"] = str(packed_report)
        run([sys.executable, ROOT / "cd_environment/build_project.py", HERE,
             f"TWC_CONSOLE_MODE={int(args.console_mode)}"], env=mastering_env)
        if args.console_mode:
            run([sys.executable, HERE / "console/prepare_boot_core.py", sdk / "jo_engine/core.c",
                 build / "jo_core_boot.c", "--verify-only"])
            for name in ("build/jo_core_boot.c", "build/jo_core_boot.o"):
                boot_core_artifacts.append(artifact_identity(name, (HERE / name).read_bytes()))
        run([sys.executable, ROOT / "native_cd_r03/tools/verify_disc.py", HERE, "--output", verification_path])
        verification = json.loads(verification_path.read_text())
        if not verification["passed"] or not verification["checks"] or not all(verification["checks"].values()):
            raise ValueError("Current disc verification is incomplete")
        if args.console_boot_jolz:
            check_verified_boot_transport(HERE, verification)
        if args.console_cd_compression:
            stream_artifacts = check_verified_stream_transport(HERE, verification)
            if stream_artifacts[:-1] != compiled_streams:
                raise ValueError("Installed streams differ from compile-time inputs")
        completed = True
    finally:
        log.close()
        text = (HERE / "build.log").read_text()
        report = {"schema": 1, "completed": completed, "kernel_only": args.kernel_only,
                  "retail_handoff_enabled": args.retail_handoff, "config634_enabled": args.config634,
                  "game_adapters_enabled": args.game_adapters,
                  "native_input_enabled": args.native_input, "native_input_region_word": args.region_word,
                  "native_backup_enabled": args.native_backup,
                  "rtc_guard_trace_enabled": args.rtc_guard_trace,
                  "rtc_io_rebase_enabled": args.rtc_io_rebase,
                  "compact_diagnostics": args.compact_diagnostics,
                  "start_edge_latch_enabled": args.start_edge_latch,
                  "action_edge_latch_enabled": args.action_edge_latch,
                  "timing_begin_enabled": args.timing_begin,
                  "timing_full_enabled": args.timing_full,
                  "transient_boot_enabled": args.transient_boot,
                  "input_before_intback_enabled": args.input_before_intback,
                  "console_mode_enabled": args.console_mode,
                  "console_cd_compression_enabled": args.console_cd_compression,
                  "console_boot_jolz_enabled": args.console_boot_jolz,
                  "console_kit_cache_enabled": args.console_kit_cache,
                  "console_audio_reuse_enabled": args.console_audio_reuse,
                  "console_demo_loop_enabled": args.console_demo_loop,
                  "saroo_enabled": args.saroo,
                  "target": "SAROO" if args.saroo else "CD_MODE",
                  "commands": commands, "diagnostics": [line for line in text.splitlines() if "warning:" in line.lower() or "error:" in line.lower()],
                  "artifacts": []}
        artifacts = ["build/kernel.elf", "build/kernel.bin", "build/transition.bin"]
        if completed and args.console_mode:
            artifacts += ["build/console_overlay.elf", "build/console_overlay.bin", "build/console_resident.bin",
                          "build/console_aux.bin", "build/console_runtime.bin", "build/console_fs_init.bin",
                          "build/console_fs_read.bin", "build/console_fs_protected.bin"]
            from console.prepare_console import EXTRA_EXPORTS
            artifacts += ["build/"+name+".bin" for name,_,_ in EXTRA_EXPORTS]
        if not args.kernel_only:
            artifacts += ["game.elf", "game.raw", "game.ip.bin", "game.iso", "game.bin", "game.cue",
                          "payload_manifest.json", "disc_verification.json", "cd/PROGRAM.BIN"]
            if args.console_cd_compression:
                artifacts.append("build/packed_assets.json")
            if args.console_boot_jolz:
                artifacts.append("cd/BOOTPG.BIN")
        if completed:
            report["artifacts"].extend(boot_core_artifacts)
            report["artifacts"].extend(stream_artifacts)
            for name in artifacts:
                p = HERE / name
                if p.exists():
                    report["artifacts"].append(artifact_identity(name, p.read_bytes()))
        pending = report_path.with_suffix(".json.tmp")
        pending.write_text(json.dumps(report, indent=2) + "\n")
        pending.replace(report_path)
    print(json.dumps({"project": str(HERE), "cue": str(HERE / "game.cue"), "retail_handoff": args.retail_handoff,
                      "config634": args.config634, "game_adapters": args.game_adapters,
                      "native_input": args.native_input,
                      "native_backup": args.native_backup,
                      "rtc_guard_trace": args.rtc_guard_trace,
                      "rtc_io_rebase": args.rtc_io_rebase,
                      "compact_diagnostics": args.compact_diagnostics,
                      "start_edge_latch": args.start_edge_latch,
                      "action_edge_latch": args.action_edge_latch,
                      "timing_begin": args.timing_begin,
                      "timing_full": args.timing_full,
                      "transient_boot": args.transient_boot,
                      "input_before_intback": args.input_before_intback,
                      "console_mode": args.console_mode,
                      "console_cd_compression": args.console_cd_compression,
                      "console_boot_jolz": args.console_boot_jolz,
                      "console_kit_cache": args.console_kit_cache,
                      "console_audio_reuse": args.console_audio_reuse,
                      "console_demo_loop": args.console_demo_loop,
                      "saroo": args.saroo,
                      "target": "SAROO" if args.saroo else "CD_MODE",
                      "diagnostics": report["diagnostics"]}))


if __name__ == "__main__":
    main()
