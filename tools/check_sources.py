#!/usr/bin/env python3
"""Check the published source manifest and run ROM-independent host contracts.

This does not claim Saturn execution. It can run in a fresh clone without the
SDK, ROM, BIOS, emulator, game assets or external Python packages.
"""
from pathlib import Path
import argparse
import hashlib
import json
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--manifest-only", action="store_true")
    args = p.parse_args()
    manifest = json.loads((ROOT / "docs/source_manifest.json").read_text())
    failures = []
    for item in manifest["files"]:
        path = ROOT / item["path"]
        if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != item["sha256"]:
            failures.append(item["path"])
    if failures:
        raise SystemExit("Source manifest mismatch: " + ", ".join(failures))
    results = []
    if not args.manifest_only:
        native = ROOT / "native_cd_r03/boot_analysis/native_input"
        backup = ROOT / "native_cd_r03/boot_analysis/native_backup"
        timing = backup / "timing_begin"
        rtc = ROOT / "native_cd_r03/boot_analysis/rtc_guard_contract"
        start = ROOT / "native_cd_r03/boot_analysis/input_injection/edge_retention"
        boot = ROOT / "native_cd_r03/original_boot"
        actions = boot / "action_edges"
        console = boot / "console"
        bridge = ROOT / "native_cd_r03/asset_tools/stv_services"
        cd = ROOT / "native_cd_r03/asset_tools/cd_backend"
        cases = [
            ("bounded_wide_fnv", [boot / "common/test_fnv.c"]),
            ("native_input", [native / "test_native_input.c", native / "twc_native_input.c"]),
            ("pad", ["-DTWC_PAD_HOST_TEST", bridge / "test_pad.c", bridge / "twc_pad.c", bridge / "twc_pad_hw.c"]),
            ("bridge610", ["-I" + str(native), bridge / "test_bridge.c", bridge / "twc_pad.c",
                           bridge / "twc_stv_clock.c", bridge / "twc_stv_bridge.c", native / "twc_native_input.c"]),
            ("native_backup", [backup / "test_native_backup.c", backup / "twc_native_backup.c"]),
            ("timing_begin", ["-DTWC_TIMING_BEGIN_HOST_TEST", "-I" + str(backup),
                              timing / "test_timing_begin.c", timing / "twc_timing_begin.c", backup / "twc_native_backup.c"]),
            ("rtc_guard", ["-DTWC_RTC_GUARD_HOST_TEST", rtc / "test_rtc_guard.c", rtc / "twc_rtc_guard.c"]),
            ("start_edges", ["-DTWC_START_EDGES_HOST_TEST", "-I" + str(native),
                             start / "test_start_edges.c", start / "twc_start_edges.c", native / "twc_native_input.c"]),
            ("action_edges", ["-DTWC_START_EDGES_HOST_TEST", "-I" + str(boot / "input"),
                              "-I" + str(boot / "common"), actions / "test_action_edges.c",
                              actions / "twc_action_edges.c", boot / "input/twc_native_input.c",
                              boot / "common/twc_be.c"]),
            ("console_input", ["-DTWC_CONSOLE_MODE=1", "-I" + str(boot / "input"),
                               "-I" + str(boot / "common"), boot / "input/test_console_input.c",
                               boot / "input/twc_native_input.c", boot / "input/twc_pad.c",
                               boot / "input/twc_stv_bridge.c", boot / "input/twc_stv_clock.c",
                               boot / "common/twc_be.c"]),
            ("console_settings", [console / "test_console_settings.c", console / "console_settings.c"]),
            ("console_storage", ["-DTWC_CONSOLE_STORAGE_HOST_TEST", "-DTWC_CONSOLE_STORAGE_WAIT_LIMIT=32",
                                 console / "test_console_storage.c", console / "console_storage.c",
                                 console / "console_settings.c"]),
            ("console_crt_math", [console / "test_crt_math.c", console / "crt_math.c"]),
            ("cd_reader", [cd / "test_cd_reader.c", cd / "twc_cd_reader.c"]),
            ("cd_hardware_events", ["-DTWC_CD_HW_HOST_TEST", boot / "backend/test_cd_hw.c",
                                     boot / "backend/twc_cd_hw.c"]),
            ("cd_burst_reader", [boot / "backend/test_cd_burst_reader.c",
                                  boot / "backend/twc_cd_reader.c"]),
            ("cd_directory_cache", [boot / "backend/test_cd_directory_cache.c",
                                     boot / "backend/twc_cd_reader.c"]),
        ]
        with tempfile.TemporaryDirectory(prefix="twc98-contracts-") as temp:
            for name, sources in cases:
                exe = Path(temp) / name
                command = ["cc", "-std=c99", "-O2", "-Wall", "-Wextra", "-Werror", *sources, "-o", exe]
                subprocess.run([str(x) for x in command], check=True, cwd=ROOT)
                result = subprocess.run([str(exe)], check=True, text=True, capture_output=True)
                results.append({"name": name, "passed": True, "output": result.stdout.strip()})
        for name, folder, pattern in [
            ("report_profiles", "native_cd_r03/tests", "test_report_profile.py"),
            ("capture_output", "native_cd_r03/tests", "test_capture_output.py"),
            ("build_profiles", "native_cd_r03/original_boot/tests", "test_build_profiles.py"),
            ("saroo_target_profile", "native_cd_r03/original_boot/tests", "test_saroo_profile.py"),
            ("boot_status", "native_cd_r03/original_boot/tests", "test_boot_status.py"),
            ("extended_audio", "native_cd_r03/original_boot/tests", "test_extended_audio.py"),
            ("cold_backup", "native_cd_r03/original_boot/tests", "test_cold_backup.py"),
            ("console_gateway", "native_cd_r03/original_boot/tests", "test_console_gateway.py"),
            ("console_ui", "native_cd_r03/original_boot/tests", "test_console_ui.py"),
            ("console_controls", "native_cd_r03/original_boot/tests", "test_console_controls.py"),
            ("console_runtime", "native_cd_r03/original_boot/tests", "test_console_runtime.py"),
            ("console_crt_phase", "native_cd_r03/original_boot/tests", "test_console_crt_phase.py"),
            ("arcade_draw", "native_cd_r03/original_boot/tests", "test_arcade_draw.py"),
            ("boot_program_stream", "native_cd_r03/original_boot/tests", "test_boot_program_stream.py"),
            ("boot_program_transport", "native_cd_r03/original_boot/tests", "test_boot_program_transport.py"),
            ("boot_core_derivation", "native_cd_r03/original_boot/tests", "test_boot_core.py"),
            ("boot_build_completion", "native_cd_r03/original_boot/tests", "test_boot_build_completion.py"),
            ("boot_loading", "native_cd_r03/original_boot/tests", "test_boot_loading.py"),
            ("boot_presentation", "native_cd_r03/original_boot/tests", "test_boot_presentation.py"),
            ("handoff_display", "native_cd_r03/original_boot/tests", "test_handoff_display.py"),
            ("kernel_display_handoff", "native_cd_r03/original_boot/tests", "test_kernel_display_handoff.py"),
            ("kernel_video_ownership", "native_cd_r03/original_boot/tests", "test_kernel_video_ownership.py"),
            ("cd_exact_tail_and_index", "native_cd_r03/original_boot/tests", "test_cd_fast_path.py"),
            ("lossless_codec", "native_cd_r03/original_boot/tests", "test_lz_codec.py"),
            ("motion_predictor_sh2", "native_cd_r03/original_boot/tests", "test_motion_predict_sh2.py"),
            ("packed_iso_mastering", "cd_environment/tests", "test_packed_iso.py"),
            ("packed_resource_reads", "native_cd_r03/original_boot/tests", "test_kernel_packed_reads.py"),
            ("destination_capacity_contract", "native_cd_r03/original_boot/tests", "test_destination_capacity.py"),
            ("packed_resource_manifest", "native_cd_r03/original_boot/tests", "test_packed_manifest.py"),
            ("selector_kit_cache", "native_cd_r03/original_boot/tests", "test_kit_cache.py"),
            ("resident_audio_reuse", "native_cd_r03/original_boot/tests", "test_audio_reuse.py"),
            ("original_sequence_loop", "native_cd_r03/original_boot/tests", "test_seq_loop.py"),
            ("demo_stop_and_cleanup", "native_cd_r03/original_boot/tests", "test_demo_exit.py"),
            ("verified_table_transport", "native_cd_r03/original_boot/tests", "test_table_transport.py"),
            ("guarded_motion_reuse", "native_cd_r03/original_boot/tests", "test_motion_reuse.py"),
            ("capture_paths", "native_cd_r03/tests", "test_capture_paths.py"),
            ("repeated_sessions", "native_cd_r03/boot_analysis/native_backup/timing_full_inspection", "test_session_delta.py"),
            ("release_package_identity", "tools", "test_package_console_release.py"),
        ]:
            command = [sys.executable, "-m", "unittest", "discover", "-s", folder, "-p", pattern]
            result = subprocess.run(command, cwd=ROOT, check=True, text=True, capture_output=True)
            results.append({"name": name, "passed": True, "output": result.stderr.strip()})
    print(json.dumps({"passed": True, "manifest_files": len(manifest["files"]), "host_contracts": results,
                      "scope": "Source integrity and host contracts; not native game execution"}, indent=2))


if __name__ == "__main__":
    main()
