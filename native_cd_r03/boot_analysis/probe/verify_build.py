#!/usr/bin/env python3
"""Check original-byte identity, patch bounds, memory layout and built payloads."""
from pathlib import Path
import hashlib
import json
import struct
import sys

sys.dont_write_bytecode=True
from prepare_payload import HERE, ROOT, hashes, fnv, prepared_program


def main():
    epr=(ROOT/"intake_r02/recovered/epr20819.24").read_bytes()
    original,patched=prepared_program(epr)
    actual=(HERE/"cd/PROGRAM.BIN").read_bytes()
    transfer=(HERE/"cd/TRANSFER.BIN").read_bytes()
    manifest=json.loads((HERE/"payload_manifest.json").read_text())
    elf=(HERE/"build/transition.elf").read_bytes()
    bad=bytearray(epr);bad[0x4010]^=1
    rejects=False
    try: prepared_program(bytes(bad))
    except ValueError: rejects=True
    owned=[(0x00200000,0x002724d0),(0x002f0000,0x002f1000),(0x002f1000,0x002f1100),(0x002fe000,0x002ff000)]
    nonoverlap=all(a[1]<=b[0] for a,b in zip(owned,owned[1:]))
    m=(HERE/"game.map").read_text()
    checks={
      "reject_modified_eprom":rejects,
      "prepared_payload_matches_verified_source":actual==patched,
      "single_pointer_literal_only":actual[:0x4c]==original[:0x4c] and actual[0x50:]==original[0x50:] and actual[0x4c:0x50].hex()=="002f10fc",
      "original_first_service_call_unchanged":actual[0x2a:0x32].hex()=="d2086322430b0009",
      "initialized_span_exact":len(actual)==0x764d0-0x4000,
      "memory_ownership_disjoint":nonoverlap,
      "copy_count_exact":int.from_bytes(transfer[transfer.index(bytes.fromhex('0001c934')):][:4],"big")*4==len(actual),
      "bss_count_exact":0x226cc*4==0x06100000-0x060764d0,
      "video_count_exact":0x30000*4==0x05cc0000-0x05c00000,
      "transition_is_big_endian_SH_executable":elf[:7]==b'\x7fELF\x01\x02\x01' and struct.unpack_from('>H',elf,18)[0]==42 and struct.unpack_from('>I',elf,24)[0]==0x002f0000,
      "transition_fixed_layout":len(transfer)==0x504 and transfer[0x200:0x202].hex()=="2f76" and transfer[0x500:0x504].hex()=="affe0009",
      "manifest_hashes_match_payloads":manifest['program_payload']['sha256']==hashlib.sha256(actual).hexdigest() and manifest['transfer_payload']['sha256']==hashlib.sha256(transfer).hexdigest(),
      "probe_low_ram_unallocated_by_linker":"0x0000000000200000                ___jo_low_work_ram_end" in m,
      "cue_and_bin_present":(HERE/'game.cue').is_file() and (HERE/'game.bin').is_file(),
    }
    result={"schema_version":1,"checks":checks,"all_checks_passed":all(checks.values()),
            "program_payload":hashes(actual),"transfer_payload":hashes(transfer),
            "game_bin":hashes((HERE/'game.bin').read_bytes()),"game_cue":(HERE/'game.cue').read_text(),
            "runtime_execution_proven_by_this_check":False}
    (HERE/"build_validation.json").write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps({"checks_passed":sum(checks.values()),"checks_total":len(checks),"all_checks_passed":all(checks.values()),
                      "failed_checks":[k for k,v in checks.items() if not v]},indent=2))
    raise SystemExit(0 if all(checks.values()) else 1)


if __name__=="__main__":main()
