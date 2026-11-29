#!/usr/bin/env python3
"""Build the bounded native backup adapter and audit its supplied-byte sources."""
from pathlib import Path
import hashlib
import json
import struct
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]


def run(argv):
    p = subprocess.run(argv, cwd=HERE, text=True, capture_output=True)
    if p.returncode:
        raise RuntimeError(p.stdout + p.stderr)
    return p.stdout


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    build = HERE / "build"
    build.mkdir(exist_ok=True)
    run(["cc", "-std=c99", "-O2", "-Wall", "-Wextra", "-Werror",
         "twc_native_backup.c", "test_native_backup.c", "-o", "build/test_native_backup"])
    host = json.loads(run([str(build / "test_native_backup")]))
    cc = ROOT / "cd_environment/sdk/joengine-2026.7/Compiler/LINUX/bin/sh-none-elf-gcc-8.2.0"
    command = [str(cc), "-m2", "-mb", "-Os", "-ffreestanding", "-fno-builtin",
               "-fomit-frame-pointer", "-ffunction-sections", "-fdata-sections",
               "-Wall", "-Wextra", "-Werror", "-c", "twc_native_backup.c",
               "-o", "build/twc_native_backup.o"]
    run(command)
    obj = (build / "twc_native_backup.o").read_bytes()
    assert obj[:7] == b"\x7fELF\x01\x02\x01"
    h = struct.unpack_from(">16sHHIIIIIHHHHHH", obj)
    assert h[2] == 42
    sec = [struct.unpack_from(">10I", obj, h[6] + i*h[11]) for i in range(h[12])]
    strings = sec[h[13]]
    names = obj[strings[4]:strings[4]+strings[5]]
    sections, undefined = [], []
    for s in sec:
        name = names[s[0]:].split(b"\0", 1)[0].decode()
        if s[2] & 2:
            sections.append({"name": name, "bytes": s[5], "flags": s[2]})
        if s[1] == 2:
            st = sec[s[6]]
            syms = obj[st[4]:st[4]+st[5]]
            for p in range(s[4], s[4]+s[5], s[9]):
                sn, _, _, _, _, ndx = struct.unpack_from(">IIIBBH", obj, p)
                if sn and ndx == 0:
                    undefined.append(syms[sn:].split(b"\0", 1)[0].decode())
    assert not undefined, undefined
    jp_path = ROOT / "native_cd_r03/private_stv_reference/epr-20091.ic8"
    raw = jp_path.read_bytes()
    assert sha(raw) == "ac778ec04aaa4df296d30743536da3de31281f8ae5c94d7be433dcc84e25d85b"
    jp = bytearray(raw)
    jp[0::2], jp[1::2] = raw[1::2], raw[0::2]
    game_path = ROOT / "intake_r02/recovered/epr20819.24"
    game = game_path.read_bytes()
    assert hashlib.sha1(game).hexdigest() == "f66cc955181720661a0334fe67fa5750ddf9758b"
    ranges = {
        "63c_selected_base": (0x372c, 0x3744),
        "640_counter": (0x3744, 0x3758),
        "644_dispatch_and_odd_byte_access": (0x30812, 0x30878),
        "674_selected_stats_reset": (0x3a9c, 0x3afe),
        "selected_stats_template_copy": (0x4908, 0x4988),
        "zero_stats_template": (0x67b8, 0x67f4),
        "688_timing": (0x3842, 0x39d4),
        "statistics_add": (0xecc, 0xefc),
    }
    assert jp[0x67b8:0x67f4] == bytes(60)
    assert jp[0x30812:0x3081c].hex() == "4408c701014e412b0009"
    assert game[0xf40:0xf42].hex() == "1a01"
    table = [int.from_bytes(jp[p:p+4], "big") for p in range(0x31c10, 0x31c50, 4)]
    assert table == [9,9,9,9,24,9,9,9,9,9,9,9,9,9,9,9]
    usa_raw = (ROOT / "research_hw/recovered/epr-17952a.ic8").read_bytes()
    assert sha(usa_raw) == "bac5a52794cf424271f073df228e0b0eb042dede6a3b829eb49abf155e7e0137"
    usa = bytearray(usa_raw)
    usa[0::2], usa[1::2] = usa_raw[1::2], usa_raw[0::2]
    assert int.from_bytes(jp[0x3068:0x306a], "big") == 0x1000
    assert int.from_bytes(usa[0x3068:0x306a], "big") == 0x4000
    assert jp[0x3018:0x3020] == usa[0x3018:0x3020]
    assert jp[0x31c10:0x31c50] == usa[0x31c10:0x31c50]
    provenance = {
        "bios": {"filename": jp_path.name, "region": "Japan", "raw_sha256": sha(raw),
                 "cpu_order": "adjacent bytes swapped in every16-bitword",
                 "ranges": {name: {"start": hex(lo), "end_exclusive": hex(hi),
                                  "cpu_bytes_sha256": sha(jp[lo:hi])}
                            for name, (lo, hi) in ranges.items()}},
        "game": {"filename": game_path.name, "sha1": hashlib.sha1(game).hexdigest(),
                 "cpu_order": "file order", "runtime_pc_bias": "0x06000000",
                 "ranges": {"checksum": ["0x4a20", "0x4a6c"],
                            "checksum_store": ["0x4a6c", "0x4a8a"],
                            "startup_validation_and_clear": ["0x4a8a", "0x4b38"],
                            "score_records_store": ["0x4b38", "0x4c00"]}},
        "profile_region": {
            "source_instruction_range": "CPU ROM3018..301e",
            "source_literal": "CPU W3068",
            "original_destination": "L06000248",
            "jp_epr20091_value": "0x1000", "usa_epr17952a_value": "0x4000",
            "usa_raw_sha256": sha(usa_raw),
            "credit_cap_table_cpu_rom": "0x31c10",
            "credit_cap_table": table,
            "credit_cap_table_identical_in_supplied_jp_and_usa": True,
            "policy": "Select an explicit source-derived ST-V profile. Do not read a similarly addressed retail BIOS field as if it had the same meaning."},
    }
    (HERE / "source_provenance.json").write_text(json.dumps(provenance, indent=2) + "\n")
    core = {"read_be", "write_be", "twc_backup_base", "twc_backup_reset_stats",
            "twc_backup_init", "twc_backup_access"}
    core_size = sum(s["bytes"] for s in sections
                    if s["name"].removeprefix(".text.") in core)
    result = {"host_contract": host, "sh2_compile_succeeded": True,
              "sh2_text_and_constants_bytes": sum(s["bytes"] for s in sections),
              "caller_owned_state_bytes": host["state_bytes"],
              "core_63c_644_674_code_literal_bytes": core_size,
              "core_code_and_state_bytes_before_link_alignment_and_wrappers": core_size + host["state_bytes"],
              "undefined_external_symbols": undefined, "sections": sections,
              "compile_command": command, "source_sha256": sha((HERE/"twc_native_backup.c").read_bytes()),
              "header_sha256": sha((HERE/"twc_native_backup.h").read_bytes()),
              "object_sha256": sha(obj),
              "actual_saturn_or_sh2_execution_performed": False,
              "independent_read_only_review": {
                  "reviewer": "prior_art",
                  "result": "No concrete bounds or ABI blocker found for the supported fresh slot0 call set.",
                  "integration_note": "Invoke record_start once after an accepted664 transaction. Do not rebuild selected counters from cumulative diagnostic counters after reset_stats."},
              "scope": "Bounded fresh slot0 score storage and selected statistics, with exact observed688 timing commands; private volatile home-console storage."}
    (HERE / "verification.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({k: v for k, v in result.items() if k not in ("sections", "compile_command")}, indent=2))
    print(json.dumps(sections, indent=2))


if __name__ == "__main__":
    main()
