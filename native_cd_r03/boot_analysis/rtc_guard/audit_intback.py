#!/usr/bin/env python3
"""Read-only INTBACK phase/acknowledgement audit of frozen run14 evidence.

Reads the verified EPR, the official Mednafen 1.32.1 source and saved states.
Writes only this directory's JSON/text evidence. Never patches or runs a game.
"""
from pathlib import Path
import hashlib
import json
import re
import runpy
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
EPR_SHA = "01fffeb510af9b3d37ff0c702f91f12562096a091a81e8afe1cef30f5dec7f2c"
SMPC_SHA = "79ff38d8450494dfd4cbfc40eded6cf5515c18c28e549963e8da92c6c2e0a306"
RUNS = (
    "run14", "run14_video", "run14_right", "run14_right_delayed",
    "run14_confirm_a", "run14_right_held_diagnostic", "run15",
)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    epr = (ROOT / "intake_r02/recovered/epr20819.24").read_bytes()
    smpc_bytes = (HERE / "mednafen_reference/smpc.cpp").read_bytes()
    assert sha(epr) == EPR_SHA and len(epr) == 0x100000
    assert sha(smpc_bytes) == SMPC_SHA
    smpc = smpc_bytes.decode()
    be32 = lambda p: int.from_bytes(epr[p:p + 4], "big")

    # Expand the original state-machine macros with the host preprocessor.
    # No Mednafen program is compiled, linked or executed. No invented state
    # numbers: both the bias and the case/assignment counters come from source.
    a = smpc.index("#define SMPC_WAIT_UNTIL_COND_SHORT")
    b = smpc.index("static unsigned RTC_BCDInc", a)
    c = smpc.index("enum : int { SubPhaseBias")
    d = smpc.index("void SMPC_SetVBVS", c)
    expanded = subprocess.run(
        ["cpp", "-P", "-x", "c++", "-"], input=smpc[a:b] + smpc[c:d],
        text=True, capture_output=True, check=True,
    ).stdout
    bias_match = re.search(r"SubPhaseBias = (\d+) \+ 1", expanded)
    assert bias_match
    bias = int(bias_match.group(1)) + 1
    line = next(x.strip() for x in expanded.splitlines()
                if "if(!((!vb) || PendingVB))" in x)
    phase_counter = int(re.search(r"SubPhase = (\d+) -", line).group(1))
    phase = phase_counter - bias - 1
    assert phase == 29
    case_counter = int(re.search(r"case (\d+):", line).group(1))
    assert case_counter - bias == phase
    initial = next(x.strip() for x in expanded.splitlines()
                   if "(bool)(IREG[0] & 0x80) == JRS.NextContBit" in x)
    initial_phase = int(re.search(r"SubPhase = (\d+) -", initial).group(1)) - bias - 1
    assert initial_phase == 27
    (HERE / "intback_counter_expansion.txt").write_text(
        "Official smpc.cpp SHA256 " + SMPC_SHA + "\n"
        "Only source macros and SMPC_Update were preprocessed with cpp.\n"
        f"SubPhaseBias={bias}; initial acknowledgement wait={initial_phase}; "
        f"VBlank-end wait={phase}.\n\n" + initial + "\n\n" + line + "\n"
    )

    checks = {
        "source_reads_SR_at_20100061": be32(0x62a8c) == 0x20100061,
        "source_IREG0_address": be32(0x62a90) == 0x20100001,
        "source_oreg_address": be32(0x62a94) == 0x20100021,
        "status_shadow_address": be32(0x62aac) == 0x060fffbe,
        "ireg0_shadow_address": be32(0x62ab0) == 0x060fffbf,
        "ready_flag_address": be32(0x62aa8) == 0x060fffb9,
        "status_vs_pad_branch": epr[0x62a38:0x62a50].hex() ==
            "6020c9f0cb0cc8808f046403bf3a0009a0020009bf540009",
        "continue_toggles_bit80_and_writes_IREG0": epr[0x62a5a:0x62a66].hex() ==
            "c82089056020ca8022008030",
        "final_packet_tas_ready_branch": epr[0x62a6a:0x62a7a].hex() ==
            "d30fc8808d04431b6020cb4022008030",
        "vblank_sgl_literal": be32(0x5e904) == 0x0605dd14,
        "vblank_service610_literal": be32(0x5e928) == 0x06000610,
        "mode3_skip_source": "if(JRS.Mode[JRS.CurPort] & 0x2)\n\tcontinue;" in smpc,
        "normal_command_completion_clears_busy":
            "ExecutingCommand = -1;\n   SF = false;\n   continue;" in smpc,
        "sf_read_preserves_bus_bits": "ret &= ~0x01;\n\tret |= SF;" in smpc,
        "legacy_state_fix_is_version_gated": "if(load < 0x00103100)" in smpc,
    }
    assert all(checks.values()), checks

    ranges = [(0x628bc, 0x628f8, "Status/RTC copy"),
              (0x628f8, 0x629ae, "JAMMA packet producer and literals"),
              (0x62a26, 0x62ab4, "SMPC interrupt acknowledgement and literals")]
    listing = []
    for lo, hi, title in ranges:
        listing.append(f"\n{title}; EPR [{lo:06x},{hi:06x}); "
                       f"SHA256 {sha(epr[lo:hi])}\n")
        addrs = range(lo, hi, 2)
        raw = "".join(f"{0x06000000 + p:08x} {epr[p:p+2].hex()}\n" for p in addrs)
        output = subprocess.run([str(ROOT / "research_hw/dasm/sh2_dasm")],
                                input=raw, text=True, capture_output=True, check=True)
        for p, text in zip(addrs, output.stdout.splitlines()):
            listing.append(f"{0x06000000+p:08x} {epr[p:p+2].hex()} {text}\n")
    (HERE / "intback_ack_disassembly.txt").write_text("".join(listing))

    reader = runpy.run_path(str(ROOT / "cd_environment/read_state_memory.py"))
    fields_wanted = (
        "SF", "SR", "ExecutingCommand", "PendingCommand", "SubPhase",
        "ClockCounter", "PendingVB", "vb", "vsync", "IR0WX", "IR0WA", "IREG",
        "JRS.NextContBit", "JRS.Mode", "JRS.CurPort", "BusBuffer",
    )
    captures = []
    for run in RUNS:
        folder = ROOT / "native_cd_r03/original_boot/evidence" / run
        states = list((folder / "emulator_state").rglob("*.mca"))
        if len(states) != 1:
            captures.append({"run": run, "status": "exactly one autosave unavailable"})
            continue
        stored, data, fields, _ = reader["load_state"](states[0])
        _, high = reader["memory_bytes"](fields, "WorkRAMH")
        field_hex = {n: fields[("SMPC", n)][1].hex() for n in fields_wanted}
        little = lambda n: int.from_bytes(fields[("SMPC", n)][1], "little")
        receipt = json.loads((folder / "run.json").read_text())
        capture_checks = {
            "phase29_busy_intback_in_vblank": little("SubPhase") == 29 and
                little("ExecutingCommand") == 0x10 and little("SF") == 1 and
                little("vb") == 1 and little("PendingVB") == 0,
            "initial_continue_complete": little("IR0WA") == 0 and
                little("JRS.NextContBit") == 0 and field_hex["IREG"].startswith("80"),
            "zero_byte_port_modes": field_hex["JRS.Mode"] == "0303" and
                fields[("SMPC", "IREG")][1][1] == 0xf8,
            "original_ack_instructions_intact": high[0x62a26:0x62a8c] == epr[0x62a26:0x62a8c],
            "current_version_skips_legacy_state_fix":
                int.from_bytes(data[16:20], "little") >= 0x00103100,
        }
        assert all(capture_checks.values()), (run, capture_checks)
        frame_at = 0x33d4  # Pinned run14/15 ELF:060033d4, TwcStvFrameState48B.
        frame_names = ("raw0", "raw1", "samples", "busy", "connected", "unsupported",
                       "last_sf", "last_sr", "frames", "clock_counter", "last_error", "private_commits")
        native_frame = {name: int.from_bytes(high[frame_at + 4*i:frame_at + 4*i + 4], "big")
                        for i, name in enumerate(frame_names)}
        injection = receipt.get("input_injection") or {}
        captures.append({
            "run": run, "state_sha256": sha(stored),
            "state_version_hex": f"{int.from_bytes(data[16:20], 'little'):08x}",
            "smpc_serialized_hex": field_hex,
            "original_ack_sha256": sha(high[0x62a26:0x62a8c]),
            "ready_and_status_shadow_fffb9_to_fffbf_hex": high[0xfffb9:0xfffc0].hex(),
            "sgl_status_rtc_hex": high[0x5e158:0x5e16c].hex(),
            "checks": capture_checks,
            "native_frame": native_frame,
            "capture_mode": receipt.get("capture_mode"),
            "receipt_source_run": receipt.get("source_run"),
            "receipt_resume_verified": receipt.get("resume_verified"),
            "receipt_input_validated": injection.get("validated"),
            "receipt_input_validation": injection.get("validation"),
            "scope": "Saved-state observation only. A deliberately held/incomplete input "
                     "script is not relabeled a completed capture by this audit.",
        })

    result = {
        "schema": 1, "scope": "Read-only source and frozen captured-state audit; no game execution or patch.",
        "epr_sha256": EPR_SHA, "mednafen_smpc_cpp_sha256": SMPC_SHA,
        "official_archive_provenance": "mednafen_reference/provenance.json",
        "source_checks": checks,
        "phase_proof": {"subphase_bias": bias, "initial_continue_wait": initial_phase,
                        "vblank_end_wait": phase, "expanded_case_counter": case_counter,
                        "assignment_counter": phase_counter},
        "source_acknowledgement": [
            "06062a38..42 derives status=(SR&f0)|0c and retains it in R4.",
            "Status bit80 clear selects the RTC/status copy at060628bc; bit80 set selects JAMMA packet production at060628f8.",
            "When status bit20 is set,06062a5e..64 toggles IREG0 shadow bit80 and writes actual20100001.",
            "When bit20 is clear,06062a70 marks060fffb9 ready via TAS. For a bit80 packet the following OR40 writes shadow060fffbf and RAM060fffb9; it is not an additional actual IREG write.",
            "In the observed zero-byte mode, the emulator completes final peripheral reporting without waiting for another acknowledgement, then clears SF. The final RAM write alone is not evidence of a stuck INTBACK.",
        ],
        "captured_phase_interpretation": [
            "SubPhase29/vb1/PendingVB0 is the ordinary INTBACK wait for VBlank to end, after initial status continuation.",
            "IREG80f8f0 and NextContBit0 plus IR0WA0 agree with that completed continuation.",
            "F8 selects mode3 for both physical ports; neither port is read by this INTBACK. Digital records instead come from the converted game's JAMMA shadow.",
            "Native SF11 and serialized SF01 are compatible: the emulator's SF read returns BusBuffer upper bits plus the busy bit.",
            "Repeated equal final SubPhase values do not by themselves establish that the same command remained stuck; captures occur at a repeated frame phase and status RTC advances.",
            "The native sampler's busy-at-every-tick observation remains an actual upstream input failure. Scheduling/ownership is the source-supported candidate; no change is made here.",
            "Parent's fresh180-second run15 repeats samples3681 and busy5949 with9630 frames and complete SDL event submission, reproducing the failure without checkpoint resume.",
        ],
        "limits": [
            "Source identifies the emulator version and command semantics; the supplied AppImage was not rebuilt from this archive.",
            "The parent ran the fresh uninterrupted run15 control. This audit reads its receipt/state but launches no emulator.",
            "This audit does not weaken the SF gate, move callbacks, or extend input latches.",
        ],
        "captures": captures,
    }
    (HERE / "intback_ack_review.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({"source_checks": len(checks), "captures": len(captures),
                      "capture_checks": sum(len(x.get("checks", {})) for x in captures),
                      "subphase29": "INTBACK JR_WAIT(!vb)",
                      "output": str(HERE / "intback_ack_review.json")}, indent=2))


if __name__ == "__main__":
    main()
