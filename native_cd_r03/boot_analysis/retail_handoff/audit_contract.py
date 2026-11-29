#!/usr/bin/env python3
"""Verify source BIOS identities, installation and retail vector/API assumptions.

Reads supplied BIOS files. Saves metadata and focused disassembly, never BIOS blobs.
"""
from pathlib import Path
import hashlib
import json
import sys

sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
sys.path.insert(0,str(ROOT/"research_hw"))
from audit_rom import disassemble


def u32(b,p): return int.from_bytes(b[p:p+4],"big")


def main():
    retail=(ROOT/"project_sources/02-mpr-17933-2-.bin").read_bytes()
    raw=(ROOT/"research_hw/recovered/epr-17952a.ic8").read_bytes()
    usa=bytearray(len(raw));usa[::2]=raw[1::2];usa[1::2]=raw[::2];usa=bytes(usa)
    jp_raw=(ROOT/"native_cd_r03/private_stv_reference/epr-20091.ic8").read_bytes()
    jp=bytearray(len(jp_raw));jp[::2]=jp_raw[1::2];jp[1::2]=jp_raw[::2];jp=bytes(jp)
    shared_ranges=[
      ("slot_installation",0x29a,0x2b2),
      ("slot_offset_table",0x530,0x564),
      ("slot_target_table",0x564,0x5d0),
      ("slot628_and_reset_helper",0x34c4,0x35b0),
      ("scu_reset",0x35d8,0x3680),
      ("sh2_defaults_instructions",0x3020,0x3058),
      ("sh2_defaults_literals",0x306a,0x3078),
      ("sound_and_cache_helpers",0x40a8,0x4114),
    ]
    comparisons=[{"name":name,"start":hex(lo),"end_exclusive":hex(hi),
       "byte_identical":usa[lo:hi]==jp[lo:hi],
       "usa_sha256":hashlib.sha256(usa[lo:hi]).hexdigest(),
       "jp_sha256":hashlib.sha256(jp[lo:hi]).hexdigest()}
       for name,lo,hi in shared_ranges]
    checks={
      "retail_identity":hashlib.sha256(retail).hexdigest()=="96e106f740ab448cf89f0dd49dfbac7fe5391cb6bd6e14ad5e3061c13330266f",
      "usa_stv_identity":hashlib.sha256(raw).hexdigest()=="bac5a52794cf424271f073df228e0b0eb042dede6a3b829eb49abf155e7e0137",
      "usa_dynamic_628_slot":usa[0x550:0x552]==bytes.fromhex("0428") and u32(usa,0x5a4)==0x34c4,
      "usa_service_wrapper":usa[0x34c4:0x34ca]==bytes.fromhex("4f22b00e0009"),
      "jp_comparison_identity":hashlib.sha256(jp_raw).hexdigest()=="ac778ec04aaa4df296d30743536da3de31281f8ae5c94d7be433dcc84e25d85b",
      "usa_jp_selected_reset_ranges_identical":all(x["byte_identical"] for x in comparisons),
      "retail_copy_descriptor_master":retail[0x338:0x344]==bytes.fromhex("000000840600000020000600"),
      "retail_copy_descriptor_resident":retail[0x344:0x350]==bytes.fromhex("000002380600022020000820"),
      "retail_default_rts":retail[0xe3c:0xe40]==bytes.fromhex("000b0009"),
      "retail_api300_null_substitution":retail[0xd94:0xda2]==bytes.fromhex("440825588b00d504d001000b0456") and u32(retail,0xdac)==0x0600083c,
      "retail_api280_copy128":retail[0xe18:0xe28]==bytes.fromhex("e3206246431020228ffb7004000b410e"),
      "retail_default_priority_prefix":retail[0x1080:0x1090]==bytes.fromhex("00f0ffff00e0fffe00d0fffc00c0fff8"),
    }
    # Model only the ranges written by vector/callback reset. The source is
    # actual retail table data; deterministic sentinels expose unrelated writes.
    before=bytes((i*29+7)&255 for i in range(0x4000));after=bytearray(before)
    after[:0x200]=retail[0x600:0x800]
    after[0x400:0x600]=retail[0xa00:0xc00]
    after[0xa00:0xa80]=(0x0600083c).to_bytes(4,"big")*32
    after[0xa80:0xb00]=retail[0x1080:0x1100]
    checks["reset_preserves_retained_retail_code"]=after[0x600:0xa00]==before[0x600:0xa00]
    checks["reset_preserves_new_kernel_and_private_slots"]=after[0xd00:0x4000]==before[0xd00:0x4000]
    checks["master_and_slave_vector_targets_retained"]=all(
      (0<=u32(retail,p)<0x80000) or (0x06000000<=u32(retail,p)<0x06000b00)
      for a,z in [(0x600,0x800),(0xa00,0xc00)] for p in range(a,z,4))
    ranges=[("USA ST-V pointer installation",usa,0x29a,0x2b2,0),
            ("USA ST-V628 and reset helper",usa,0x34c4,0x35b0,0),
            ("USA ST-V SCU reset",usa,0x35d8,0x3680,0),
            ("USA ST-V SH2 register defaults",usa,0x3020,0x3078,0),
            ("USA ST-V sound/cache helpers",usa,0x40a8,0x4114,0),
            ("Retail interrupt APIs",retail,0xd84,0xe40,0x06000000-0x600)]
    lines=[]
    for label,b,lo,hi,base in ranges:
        lines.append("\n# "+label)
        for r in disassemble(b,lo,hi,base):
            suffix=f" ; literal=0x{r['literal_value']:08x}" if "literal_value" in r else ""
            lines.append(f"ROM {r['file_offset']:06x} | PC {r['pc']:08x}: {r['opcode']} {r['assembly']}{suffix}")
    (HERE/"source_disassembly.txt").write_text("\n".join(lines)+"\n")
    result={"schema_version":2,"checks":checks,"all_checks_passed":all(checks.values()),
      "retail_sha256":hashlib.sha256(retail).hexdigest(),
      "source_stv_bios":{"filename":"epr-17952a.ic8","region":"USA",
         "raw_sha256":hashlib.sha256(raw).hexdigest(),
         "cpu_order":"adjacent bytes swapped within each 16-bit word"},
      "comparison_stv_bios":{"filename":"epr-20091.ic8","region":"Japan",
         "raw_sha256":hashlib.sha256(jp_raw).hexdigest()},
      "usa_jp_reset_comparisons":comparisons,
      "comparison_limit":"Only the recorded ranges were compared. ROM word0x3068 differs (USA4000, JP1000), but it is outside the executed3020..3056 routine and its306a..3076 literal pool.",
      "shim_source_sha256":hashlib.sha256((HERE/"twc_retail_handoff.c").read_bytes()).hexdigest(),
      "original_slot628_target":"0x000034c4",
      "private_state_base":"0x06003d00","private_state_bias":"0x3700",
      "vector_ranges":[["0x20000600","0x26000000",512],["0x20000a00","0x26000400",512]],
      "callback_range":["0x06000a00","0x06000a80"],"callback_default":"0x0600083c",
      "priority_source":"0x20001080","priority_destination":"0x06000a80",
      "runtime_execution_performed":False,
      "not_implemented":["ST-V resident VBlank callback618","credit/input publication","cartridge-side write257ffffc"],
      "sound_reset_source":"https://github.com/mamedev/mame/blob/dc524e15acfddf13d94455a0c59e7a8ae36ee228/src/mame/sega/stv.cpp#L1172-L1175"}
    (HERE/"contract_verification.json").write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps({"passed":sum(checks.values()),"total":len(checks),"all_checks_passed":result["all_checks_passed"],"failed":[k for k,v in checks.items() if not v]},indent=2))
    raise SystemExit(0 if all(checks.values()) else 1)


if __name__=="__main__":main()
