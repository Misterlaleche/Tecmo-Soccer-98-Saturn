#!/usr/bin/env python3
"""Read existing controller-path snapshots, including explicitly partial captures.

This diagnostic does not launch an emulator, inject events, change memory, or
turn an incomplete input script into a successful capture receipt.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "cd_environment"))
sys.path.insert(0, str(ROOT / "native_cd_r03"))
from read_state_memory import load_state, memory_bytes
from report_profile import decode_report

FRAME = ("raw_p1 raw_p2 samples busy connected unsupported last_sf last_sr frames clock last_error commits").split()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def snapshot(run_dir, manifest, kernel):
    states = list((run_dir / "emulator_state").rglob("*.mca"))
    if len(states) != 1:
        raise ValueError("Exactly one existing MCA is required: " + str(run_dir))
    stored, _, fields, _ = load_state(states[0])
    _, ram = memory_bytes(fields, "WorkRAMH")
    symbols = manifest["kernel_symbols"]

    def memory(address, size):
        offset = address - 0x06000000
        if offset < 0 or size < 0 or offset + size > len(ram):
            raise ValueError("Read outside high work RAM")
        return ram[offset:offset + size]

    def u16(address):
        return int.from_bytes(memory(address, 2), "big")

    def u32(address):
        return int.from_bytes(memory(address, 4), "big")

    def address(name):
        return symbols[name]["address"]

    frame = dict(zip(FRAME, struct.unpack(">12I", memory(address("_twc_native_frame_state"), 48))))
    native = struct.unpack(">22I", memory(address("_twc_native_input_state"), 88))
    report = address("_twc_kernel_report")
    report_words, profile = decode_report(memory(report, symbols["_twc_kernel_report"]["bytes"]), manifest)
    sgl_base = u32(0x0605e130)
    sgl = []
    private = []
    for player in range(2):
        base = sgl_base + 24 * player
        sgl.append({"address": base, "id": memory(base, 1)[0], "record_hex": memory(base, 24).hex(),
                    "current_active_low": u16(base + 2), "press_active_low": u16(base + 4),
                    "release_active_low": u16(base + 6)})
        base = 0x06003d00 + 0x108 + player * 8
        private.append({"address": base, "current": u16(base), "previous": u16(base + 2),
                        "pressed": u16(base + 4), "released": u16(base + 6)})
    smpc = {}
    for name in ("SF", "SR", "IREG", "OREG", "ExecutingCommand", "PendingCommand", "SubPhase",
                 "DirectModeEn", "IOBusState", "DataOut", "&DataOut[0][0]", "&DataDir[0][0]",
                 "vb", "vsync", "PendingVB", "IR0WA", "IR0WX", "JRS.NextContBit"):
        value = fields.get(("SMPC", name))
        if value is not None:
            data = value[1]
            smpc[name] = {"raw_hex": data.hex()}
            if len(data) in (1, 2, 4):
                smpc[name]["serialized_little_endian_unsigned"] = int.from_bytes(data, "little")
    physical = {}
    for player in (0, 1):
        value = fields.get((f"SMPC_P{player}_Gamepad", "buttons"))
        if value is not None:
            physical[f"port{player}"] = {"serialized_raw_hex": value[1].hex(),
                                         "serialized_little_endian_unsigned": int.from_bytes(value[1], "little")}
    event_path = run_dir / "input_events.jsonl"
    event_summary = {"present": event_path.is_file()}
    if event_path.is_file():
        records = [json.loads(line) for line in event_path.read_text().splitlines() if line.strip()]
        events = [x for x in records if x["type"] == "key_event"]
        held = set()
        for event in events:
            if event["push_result"] == 1:
                (held.add if event["down"] else held.discard)(event["scancode"])
        event_summary.update({"sha256": digest(event_path.read_bytes()), "events": events,
                              "held_scancodes_at_log_end": sorted(held),
                              "script_complete": bool(records and records[-1]["type"] == "script_complete"),
                              "injector_error": any(x["type"] == "injector_error" for x in records)})
    receipt_path = run_dir / "run.json"
    receipt_summary = {"run_receipt_present": receipt_path.is_file()}
    if receipt_path.is_file():
        receipt = json.loads(receipt_path.read_text())
        receipt_summary.update({"exit_code": receipt.get("exit_code"),
                                "state_hash_in_receipt": any(x.get("sha256") == digest(stored) for x in receipt.get("autosaves", [])),
                                "inputs_unchanged_during_run": receipt.get("inputs_unchanged_during_run"),
                                "resume_requested": bool(receipt.get("resume_requested")),
                                "resume_verified": receipt.get("resume_verified"),
                                "source_autosave_sha256": receipt.get("source_autosave_sha256"),
                                "input_injection_validated": (receipt.get("input_injection") or {}).get("validated"),
                                "executed_disc_sha256": next((x["sha256"] for x in receipt.get("input_images_before_run", [])
                                                              if x["role"] == "CUE-referenced emulator input"), None),
                                "sha256": digest(receipt_path.read_bytes())})
    phase = report_words["phase"]
    return {"capture": run_dir.name, "actual_mca_sha256": digest(stored), "receipt": receipt_summary,
            "vblank_input_block_sha256": digest(memory(0x0605e748, 60)),
            "frozen_resident_matches": digest(kernel) == manifest["kernel_sha256"] and memory(0x06000d00, len(kernel)) == kernel,
            "frame": frame, "native_logical_ports": list(native[4:10]), "native_input_error": native[3],
            "native_credit_ledger": {"coins": list(native[10:12]), "awarded": native[13],
                                     "starts": list(native[14:16]), "continues": list(native[16:18]), "credits": native[20]},
            "jamma_shadow_address": address("_twc_jamma_mmio_shadow"),
            "jamma_shadow_hex": memory(address("_twc_jamma_mmio_shadow"), 12).hex(),
            "private_players": private, "sgl_players": sgl,
            "game_inputs": {name: [u16(base), u16(base + 2)] for name, base in
                            (("held", 0x06077f68), ("pressed", 0x06077f6c),
                             ("previous_pressed", 0x06077f70), ("repeat", 0x06077f74))},
            "game_input_layout_note": "Original4418..442a copies the previous pressed word77f6c to77f70 before refreshing it;77f70 is not a release word.",
            "p1_team": u16(0x06076552), "p2_team": u16(0x06076554),
            "selected_players": u16(0x06097148),
            "report_profile": profile,
            "pending_start_edges": profile["observations"].get("pending_start_edges"),
            "pending_action_edges": profile["observations"].get("pending_action_edges"),
            "pending_field_scope": profile["pending_field_scope"],
            "sgl_command_bytes": {f"{p:08x}": memory(p, 1)[0] for p in
                                  (0x060fffbd, 0x060fffba, 0x060fffb9, 0x060fff98, 0x060fffbc)},
            "phase": phase, "error": u32(report + 16), "completed_reads": u32(report + 29 * 4),
            "smpc": smpc, "physical_gamepad_serialization": physical, "events": event_summary}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_dirs", type=Path, nargs="+")
    parser.add_argument("--build-dir", type=Path, default=ROOT / "native_cd_r03/original_boot")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    manifest_path = args.build_dir / "payload_manifest.json"
    manifest = json.loads(manifest_path.read_text())
    kernel = (args.build_dir / "build/kernel.bin").read_bytes()
    snapshots = [snapshot(path, manifest, kernel) for path in args.run_dirs]
    deltas = []
    for new in snapshots[1:]:
        old = snapshots[0]
        delta = {name: new["frame"][name] - old["frame"][name] for name in ("frames", "samples", "busy")}
        delta.update({"from": old["capture"], "to": new["capture"],
                      "receipt_declares_this_resume_source": new["receipt"].get("source_autosave_sha256") == old["actual_mca_sha256"],
                      "all_added_frames_reported_busy": delta["frames"] > 0 and delta["samples"] == 0 and delta["busy"] == delta["frames"]})
        deltas.append(delta)
    result = {"schema": 2, "kind": "read-only controller-path diagnostic, not a capture-success receipt",
              "manifest_sha256": digest(manifest_path.read_bytes()), "snapshots": snapshots, "comparison": deltas,
              "limits": ["Each later snapshot is compared with the first supplied baseline. Receipt source hashes indicate whether that pair is a declared direct resume; counter differences alone do not establish continuous execution.",
                         "An incomplete event script is explicitly retained as incomplete; held input at capture is useful diagnostic evidence but not a completed input test.",
                         "SMPC gamepad serialized words are reported without guessing their internal bit representation.",
                         "No event is injected and no emulated memory is changed by this inspector."]}
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({"output": str(args.output), "all_residents_match": all(x["frozen_resident_matches"] for x in snapshots),
                      "frames_samples_busy": {x["capture"]: [x["frame"][k] for k in ("frames", "samples", "busy")] for x in snapshots},
                      "comparison": deltas}))


if __name__ == "__main__":
    main()
