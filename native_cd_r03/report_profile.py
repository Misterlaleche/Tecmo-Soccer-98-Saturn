"""Validate resident report/manifest agreement before interpreting aliased words.

The TWK4 family magic is unchanged by report v5. Archived v1/v2 manifests
predate explicit version fields; their recorded symbol size remains mandatory.
This module only decodes observations, never establishes gameplay acceptance.
"""
import struct

REPORT_LAYOUTS = ((1, 808), (2, 328), (3, 208), (4, 208), (5, 208))
REPORT_NAMES = ("magic version bytes phase error trap_slot trap_return_pc trap_call_pc "
                "trap_sr trap_sp trap_gbr trap_vbr trap_r4 trap_r5 trap_r6 trap_r7 "
                "trap_r0 trap_r1 trap_r2 trap_r3 original_entry reset_enabled reset_calls "
                "reset_result config634_enabled fs_init_calls fs_ready ordinary_reads "
                "protected_reads completed_reads log_sequence last_destination last_size "
                "last_lba last_fnv1a32 last_caller preserved_retail_before "
                "preserved_retail_before_original copied_program_fnv1a32 window_address "
                "window_bytes window_seed").split()


def validate_report_profile(report, manifest):
    """Return typed alias observations, or reject mixed/invalid profiles.

    A terminal report contains captured R0/R1, even if their bit pattern could
    look like a rebase count or pending buttons. They are never decoded as such.
    """
    version, size = report["version"], report["bytes"]
    if report["magic"] != 0x54574b34 or (version, size) not in REPORT_LAYOUTS:
        raise ValueError("Unrecognized resident report magic/version/size")
    explicit = ("report_version" in manifest, "report_bytes" in manifest)
    if any(explicit) and not all(explicit):
        raise ValueError("Incomplete report version/size in manifest")
    if all(explicit):
        if (manifest["report_version"], manifest["report_bytes"]) != (version, size):
            raise ValueError("Resident report version/size disagrees with manifest")
    elif version >= 3:
        raise ValueError("Report v3 and later require explicit manifest version/size")
    symbols = manifest["kernel_symbols"]
    symbol = symbols["_twc_kernel_report"]
    if symbol["bytes"] != size:
        raise ValueError("Resident report size disagrees with recorded symbol")

    compact = manifest.get("compact_diagnostics", False)
    start = manifest.get("start_edge_latch_enabled", False)
    actions = manifest.get("action_edge_latch_enabled", False)
    if any(type(flag) is not bool for flag in (compact, start, actions)):
        raise ValueError("Report profile flags must be boolean")
    if compact != (version >= 3):
        raise ValueError("Compact diagnostics flag disagrees with report version")
    if start != (version in (4, 5)) or actions != (version == 5):
        raise ValueError("Input latch flags disagree with resident report version")
    if actions and manifest.get("native_input_enabled") is not True:
        raise ValueError("Action edge profile requires explicit native input")
    expected_start_offset = 68 if version == 4 else None
    expected_action_offset = 68 if version == 5 else None
    if manifest.get("pending_start_report_offset") != expected_start_offset:
        raise ValueError("START pending offset disagrees with report profile")
    if manifest.get("pending_action_report_offset") != expected_action_offset:
        raise ValueError("Action pending offset disagrees with report profile")

    name = "actions" if actions else "start" if start else "none"
    pending_mask = 0x0f000f00 if actions else 0x30 if start else None
    game_mask = 0x0f000f00 if actions else 0x08000800 if start else None
    edge = manifest.get("edge_profile")
    if actions and not isinstance(edge, dict):
        raise ValueError("Report v5 requires an explicit action edge profile")
    if edge is not None:
        if not start or not isinstance(edge, dict):
            raise ValueError("Unexpected edge profile for resident report")
        expected = {"name": name, "report_version": version, "pending_mask": pending_mask,
                    "game_mask": game_mask, "pending_report_offset": 68}
        if any(edge.get(key) != value for key, value in expected.items()):
            raise ValueError("Edge profile mask/version/offset disagrees with resident report")
    if start:
        pending_symbol = symbols.get("_twc_pending_start_edges", {})
        if pending_symbol.get("address") != symbol["address"] + 68:
            raise ValueError("Pending edge symbol does not alias report R1")

    terminal = report["phase"] == 255
    pending = None if terminal or not start else report["trap_r1"]
    if pending is not None and pending & ~pending_mask:
        raise ValueError("Pending input contains bits outside the declared profile mask")
    observations = {}
    if version >= 3 and not terminal:
        observations["rtc_rebases"] = report["trap_r0"]
    if pending is not None:
        observations["pending_action_edges" if actions else "pending_start_edges"] = pending
    return {"report_version": version, "report_bytes": size, "edge_profile": name,
            "manifest_header_scope": "explicit version/size" if all(explicit)
                else "historical v1/v2 header and recorded symbol size",
            "pending_mask": pending_mask, "game_mask": game_mask,
            "pending_report_offset": 68 if start else None,
            "pending_value": pending, "terminal": terminal,
            "pending_field_scope": "trap R1" if terminal else
                "pending game-packed A/B/C/START bits" if actions else
                "pending logical START bits 0x10/0x20" if start else "captured R1; no input latch",
            "observations": observations}


def decode_report(raw, manifest):
    """Decode the fixed prefix from a complete report with a checked profile."""
    if len(raw) < 168:
        raise ValueError("Truncated resident report prefix")
    report = dict(zip(REPORT_NAMES, struct.unpack_from(">42I", raw)))
    profile = validate_report_profile(report, manifest)
    if len(raw) != report["bytes"]:
        raise ValueError("Resident report byte count does not match available data")
    return report, profile
