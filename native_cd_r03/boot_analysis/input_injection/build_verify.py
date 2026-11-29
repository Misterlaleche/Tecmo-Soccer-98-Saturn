#!/usr/bin/env python3
"""Compile a host input-event injector and test only the supplied SDL event queue."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(command, **kwargs):
    result = subprocess.run(command, cwd=HERE, text=True, capture_output=True, timeout=10, **kwargs)
    if result.returncode:
        raise RuntimeError(result.stdout + result.stderr)
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cc", default="cc")
    p.add_argument("--appdir", type=Path, default=ROOT / "cd_environment/mednafen/AppDir")
    p.add_argument("--output", type=Path, default=HERE / "verification.json")
    a = p.parse_args()
    appdir = a.appdir.resolve()
    build = HERE / "build"
    build.mkdir(exist_ok=True)
    library = build / "libtwc_sdl_input.so"
    probe = build / "queue_probe"
    commands = [
        [a.cc, "-std=c11", "-O2", "-fPIC", "-shared", "-Wall", "-Wextra", "-Werror",
         "sdl_event_inject.c", "-ldl", "-o", str(library)],
        [a.cc, "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror", "queue_probe.c",
         "-L", str(appdir / "lib"), "-l:libSDL2-2.0.so.0.3200.72",
         "-Wl,--allow-shlib-undefined", "-o", str(probe)],
    ]
    for command in commands:
        run(command)
    with tempfile.TemporaryDirectory(prefix="queue_", dir=build) as tmp:
        log = Path(tmp) / "events.jsonl"
        env = dict(os.environ, SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy",
                   LD_LIBRARY_PATH=str(appdir / "lib"), LD_PRELOAD=str(library),
                   TWC_SDL_EVENT_SCRIPT=str(HERE / "host_probe.events"),
                   TWC_SDL_EVENT_LOG=str(log), CROSS_LIBC_DLOPEN_ROOT=str(appdir))
        probe_command = [str(appdir / "lib/ld-linux-x86-64.so.2"),
                         "--library-path", str(appdir / "lib"), str(probe)]
        completed = run(probe_command, env=env)
        probe_report = json.loads(completed.stdout)
        records = [json.loads(line) for line in log.read_text().splitlines()]
        keys = [r for r in records if r["type"] == "key_event"]
        if [(r["scancode"], r["down"]) for r in keys] != [(95,1), (95,0), (40,1), (40,0)]:
            raise ValueError("Scheduled input sequence changed")
        if not all(r["push_result"] == 1 and r["elapsed_ms"] >= r["scheduled_ms"] for r in keys):
            raise ValueError("SDL push or schedule gate failed")
        if not probe_report["passed"] or not probe_report["sdl_device_state_unchanged"]:
            raise ValueError("Host queue observation failed")
        if records[-1]["type"] != "script_complete":
            raise ValueError("Scheduled releases were not all enqueued")
    cfg = ROOT / "native_cd_r03/original_boot/evidence/run08/emulator_state/mednafen.cfg"
    mappings = {}
    if cfg.is_file():
        for line in cfg.read_text().splitlines():
            if line.startswith("ss.input.port1.gamepad."):
                key, value = line.split(" ", 1)
                mappings[key] = value
        if mappings.get("ss.input.port1.gamepad.ls") != "keyboard 0x0 95" or \
           mappings.get("ss.input.port1.gamepad.start") != "keyboard 0x0 40":
            raise ValueError("Captured control mapping differs from probe schedule")
    report = {
        "schema": 1, "host_event_queue": probe_report, "event_records": records,
        "compile_commands": commands, "probe_command": probe_command,
        "source_sha256": {f: sha(HERE / f) for f in
                          ["sdl_event_inject.c", "sdl2_event_abi.h", "queue_probe.c",
                           "coin_start_4s.events", "host_probe.events"]},
        "preload_library": {"path": str(library), "bytes": library.stat().st_size,
                            "sha256": sha(library)},
        "supplied_runtime": {
            "mednafen_binary_sha256": sha(appdir / "shared/bin/mednafen"),
            "sdl2_library_sha256": sha(appdir / "lib/libSDL2-2.0.so.0.3200.72"),
            "app_launcher_sha256": sha(appdir / "AppRun"),
            "version_from_existing_log": "Mednafen1.32.1 / SDL2.32.72",
        },
        "captured_port1_mappings": mappings,
        "captured_config_sha256": sha(cfg) if cfg.is_file() else None,
        "emulator_game_execution_performed": False,
        "game_ram_or_native_input_source_modified": False,
        "scope": "A host SDL queue test plus official source-path audit; not proof the game accepted coin or START.",
        "clock": "CLOCK_MONOTONIC milliseconds since first intercepted SDL_PollEvent; not emulated frames.",
        "launcher_requirement": "AppRun requires SHARUN_ALLOW_LD_PRELOAD=1 to preserve the explicit LD_PRELOAD setting.",
        "independent_review": {
            "reviewer": "prior_art",
            "result": "No concrete bounds, queue or logging blocker found in the declared main-SDL-thread contract.",
            "capture_gate": "Require script_complete, no injector_error, all push_result1, and observed native input/credit/start effects before claiming game acceptance.",
        },
        "limits": ["script_complete means every event was enqueued, not that the game consumed it.",
                   "The source audit applies to Mednafen1.32.1; the supplied binary reports this version but was not rebuilt from source here.",
                   "Events need actual machine-state observation to prove native pad, coin and START transactions.",
                   "A delayed main event loop can deliver overdue events close together; logs expose actual times."]}
    a.output.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({"passed": True, "host_keyboard_events": len(keys),
                      "preload": str(library), "sha256": sha(library),
                      "emulator_game_execution_performed": False, "output": str(a.output)}))


if __name__ == "__main__":
    main()
