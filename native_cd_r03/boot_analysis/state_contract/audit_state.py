#!/usr/bin/env python3
"""Bounded source audit of the ST-V credit publisher and fresh-profile defaults.

This is a static audit and a Python transcription, not SH2 CPU execution.
Nothing in this script writes game payloads or console backup memory.
"""
from pathlib import Path
import hashlib
import json
import sys

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "research_hw"))
from audit_rom import disassemble


def publisher_model(window, credits, remainders):
    """Transcribe JP BIOS ROM308fe..30aae using caller-supplied backing state.

    window mirrors original RAM600..8ff. Four credits/remainders mirror odd
    backup bytes20183d05+2*p /20183d5d+2*p. Existing untouched bytes are retained.
    """
    if len(window) != 0x300 or len(credits) != 4 or len(remainders) != 4:
        raise ValueError("requires 768-byte window and four backing byte pairs")
    if any(not 0 <= x <= 255 for x in [*credits, *remainders]):
        raise ValueError("backing values must be bytes")
    out = bytearray(window)
    flags = out[0x195]
    last_player = int.from_bytes(out[0x19a:0x19c], "big") & 3
    mode = (flags & 5) if flags & 1 else (flags & 7)
    out[0x150] = (last_player << 3) | mode
    out[0x151] = 0x12 if mode & 2 else 0x11

    def eligibility(player, credit, remainder):
        if flags & 1:
            return 2
        if (credit | remainder) == 0:
            return 0
        threshold = 2 if ((flags & 2) and out[0x228 + player] == 0) else 1
        return 1 if threshold > credit else 2

    if flags & 4:
        for player in range(last_player + 1):
            start = 0x140 + 4 * player
            credit, remainder = credits[player], remainders[player]
            out[start:start + 4] = bytes((credit, remainder, out[0x190],
                                         eligibility(player, credit, remainder)))
    else:
        credit, remainder = credits[0], remainders[0]
        out[0x140:0x143] = bytes((credit, remainder, out[0x190]))
        for player in range(last_player + 1):
            out[0x143 + 4 * player] = eligibility(player, credit, remainder)
    return bytes(out)


def main():
    raw = (ROOT / "native_cd_r03/private_stv_reference/epr-20091.ic8").read_bytes()
    epr = (ROOT / "intake_r02/recovered/epr20819.24").read_bytes()
    assert len(raw) == 0x80000
    assert hashlib.sha256(raw).hexdigest() == "ac778ec04aaa4df296d30743536da3de31281f8ae5c94d7be433dcc84e25d85b"
    assert hashlib.sha1(epr).hexdigest() == "f66cc955181720661a0334fe67fa5750ddf9758b"
    cpu = bytearray(raw)
    cpu[::2], cpu[1::2] = raw[1::2], raw[::2]
    ranges = [
        ("credit_snapshot_publisher", 0x308fe, 0x30ab0, 0x06000c00 - 0x30000),
        ("publisher_main_tick_call", 0x30114, 0x3013e, 0x06000c00 - 0x30000),
        ("factory_profile_conditional_copy", 0x4a60, 0x4a7a, 0),
        ("game_profile_header_defaults", 0x48b8, 0x4908, 0),
        ("copy_longwords", 0x3690, 0x36a0, 0),
        ("copy_words", 0x3680, 0x3690, 0),
        ("profile_copy8_service", 0x4dc0, 0x4df8, 0),
    ]
    evidence = []
    lines = []
    for name, lo, hi, base in ranges:
        evidence.append({"name": name, "cpu_rom_start": hex(lo),
                         "cpu_rom_end_exclusive": hex(hi),
                         "runtime_start": hex(lo + base),
                         "sha256": hashlib.sha256(cpu[lo:hi]).hexdigest()})
        lines.append("\n# " + name)
        for r in disassemble(cpu, lo, hi, base):
            suffix = f" ; literal=0x{r['literal_value']:08x}" if "literal_value" in r else ""
            lines.append(f"ROM {r['file_offset']:06x} | PC {r['pc']:08x}: {r['opcode']} {r['assembly']}{suffix}")
    (HERE / "source_disassembly.txt").write_text("\n".join(lines) + "\n")

    factory = bytes(cpu[0x672c:0x673c])
    assert factory.hex() == "000000000100010100000000000808fd"
    profile = epr[0xf40:0xf42] + epr[0xf48:0xf50]
    assert profile.hex() == "1a010101010101010000"
    # This is an explicit hypothetical fresh slot0 state, not a captured BIOS
    # image or a claim about this user's stored arcade settings.
    window = bytearray(0x300)
    window[0x18c:0x19c] = factory
    window[0x19c:0x1a6] = profile
    window[0x50] = 0  # policy assumption: single game occupies logical slot0
    modeled = publisher_model(window, [0] * 4, [0] * 4)
    result = {
        "schema_version": 1,
        "method": "Static source inspection and Python transcription; no SH2 execution.",
        "bios": {"filename": "epr-20091.ic8", "region": "Japan",
                 "raw_sha256": hashlib.sha256(raw).hexdigest()},
        "game_program_sha1": hashlib.sha1(epr).hexdigest(),
        "source_ranges": evidence,
        "factory_system_config": {
            "condition": "ROM4994 detects invalid signature/checksums for both configuration copies; ROM4a66..4a76 selects factory defaults.",
            "source_cpu_rom": "0x0000672c", "destination": "0x0600078c",
            "copy_longwords": 4, "hex": factory.hex(),
            "derived_B790": 1, "derived_B795": 0, "derived_W79a": "0x08fd",
        },
        "game_profile_default": {
            "condition": "ROM4aa0 requests refresh of a game profile; ROM48b8 reads that logical cartridge's first0x1000 bytes.",
            "profile_destination": "0x0600079c + 10*slot_index",
            "identifier_source_epr": ["0xf40", 2],
            "identifier_hex": epr[0xf40:0xf42].hex(),
            "eight_byte_defaults_source_epr": ["0xf48", 8],
            "eight_byte_defaults_hex": epr[0xf48:0xf50].hex(),
            "whole_record_hex": profile.hex(),
        },
        "publisher": {
            "entry": "0x060014fe", "source_cpu_rom": "0x308fe",
            "snapshot_range": ["0x06000740", "0x06000754"],
            "reads": ["B06000790", "B06000795", "W0600079a",
                      "B06000828+p", "B20183d05+2*p", "B20183d5d+2*p"],
            "known_unwritten_snapshot_bytes": ["0x06000752", "0x06000753"],
            "partial_shared_mode_update": "Only740..742 and743+4*p are updated for active players; unused credit triples remain unchanged.",
            "meaning": "Credit/eligibility publication; raw controller state is supplied by different services/data.",
        },
        "conditional_fresh_state_example": {
            "assumptions": ["zeroed private window", "invalid EEPROM/factory branch",
                            "single game selected as logical slot0", "no later configuration edits",
                            "all four backing credit/remainder pairs initialized to zero"],
            "copy20_hex": modeled[0x140:0x154].hex(),
            "copy8_hex": modeled[0x19e:0x1a6].hex(),
            "is_observed_game_entry_state": False,
            "is_installed_in_native_kernel": False,
        },
        "unknowns": ["valid stored EEPROM may replace factory system/game settings",
                     "later BIOS configuration edits before game entry were not exhaustively traced",
                     "native input edge/event/credit producer and backup shadow not implemented here",
                     "private bytes752/753 require a separate producer or explicit initialization policy"],
    }
    (HERE / "state_contract.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({"bios_identity_passed": True, "program_identity_passed": True,
                      "factory_config": factory.hex(), "game_profile": profile.hex(),
                      "conditional_copy20": modeled[0x140:0x154].hex(),
                      "conditional_copy8": modeled[0x19e:0x1a6].hex(),
                      "cpu_execution_performed": False}, indent=2))


if __name__ == "__main__":
    main()
