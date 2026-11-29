#!/usr/bin/env python3
"""Independently inspect this probe's report and memory in a Mednafen autosave.

Uses the existing format-checked state reader. No emulator execution is started.
"""
from pathlib import Path
import argparse
import hashlib
import json
import sys

sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
sys.path.insert(0,str(ROOT/"cd_environment"))
from read_state_memory import load_state, memory_bytes
from prepare_payload import fnv

FIELDS={
    0x00:"magic",0x04:"version",0x08:"phase",0x0c:"error",0x10:"program_bytes",0x14:"expected_program_fnv",
    0x18:"transition_bytes",0x1c:"quiesce_flags",0x20:"bios_hash_before",0x24:"bios_hash_after",
    0x28:"program_hash_after",0x2c:"bss_nonzero_longwords",0x30:"vdp_nonzero_longwords",0x34:"validation_bits",
    0x38:"staging_address",0x3c:"transition_address",0x40:"original_entry",0x44:"requested_service_slot",
    0x48:"original_callsite",0x4c:"retail_slot628_before",0x50:"sh2_chcr0_before_disable",
    0x54:"sh2_chcr1_before_disable",0x58:"scu_dma_status",0x5c:"smpc_sf",0x60:"smpc_oreg31",
    0x64:"loader_sr",0x68:"loader_sp",0x6c:"framebuffer_manual_mode",0x70:"staged_first_opcode_pair",0x74:"copied_bytes",
    0x78:"expected_halt_address",0x7c:"cd_files_loaded",0xc0:"captured_pr",0xc4:"captured_sr",
    0xc8:"captured_gbr",0xcc:"captured_vbr",0xd0:"captured_mach",0xd4:"captured_macl",0xfc:"private_service_pointer"
}


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("state",type=Path)
    ap.add_argument("--output",type=Path,default=HERE/"runtime_validation.json")
    args=ap.parse_args()
    stored,_,fields,_=load_state(args.state)
    _,low=memory_bytes(fields,"WorkRAML");_,high=memory_bytes(fields,"WorkRAMH")
    raw=low[0xf1000:0xf1100]
    report={name:int.from_bytes(raw[off:off+4],"big") for off,name in FIELDS.items()}
    regs=[int.from_bytes(raw[0x80+4*i:0x84+4*i],"big") for i in range(16)]
    pc=int.from_bytes(fields[("SH2-M","PC")][1],"little")
    payload=(HERE/"cd/PROGRAM.BIN").read_bytes()
    vdp_vram=fields[("VDP1","VRAM")][1]
    vdp_banks=fields[("VDP1","&FB[0][0]")][1]
    draw_bank=fields[("VDP1","FBDrawWhich")][1][0]
    draw_fb=vdp_banks[draw_bank*0x40000:(draw_bank+1)*0x40000]
    checks={
      "report_magic_and_version":report["magic"]==0x54574233 and report["version"]==1,
      "terminal_service_boundary":report["phase"]==6 and report["error"]==0,
      "all_quiesce_steps_completed":report["quiesce_flags"]==0x3f,
      "reported_memory_checks_pass":report["validation_bits"]==0xf,
      "both_cd_payloads_loaded":report["cd_files_loaded"]==2,
      "private_service_pointer":report["private_service_pointer"]==0x002f0200,
      "original_call_return_pc":report["captured_pr"]==0x06004032,
      "captured_interrupt_mask_and_T":report["captured_sr"]==0xf1,
      "original_clear_arguments":regs[2:7]==[0x002f10fc,0x002f0200,0,0x05cc0000,0],
      "private_stack_balanced_to_original_push":regs[15]==0x002feffc,
      "reported_bss_and_video_clear":report["bss_nonzero_longwords"]==report["vdp_nonzero_longwords"]==0,
      "retained_bios_hashes_equal":report["bios_hash_before"]==report["bios_hash_after"]==fnv(high[:0x4000]),
      "staged_program_matches_input":low[:len(payload)]==payload,
      "executed_program_matches_input":high[0x4000:0x764d0]==payload,
      "runtime_payload_hash_matches":report["program_hash_after"]==report["expected_program_fnv"]==fnv(payload),
      "independent_full_bss_is_zero":not any(high[0x764d0:]),
      "cpu_in_terminal_loop":0x002f0500<=pc<=0x002f0508,
      "framebuffer_swap_is_manual":report["framebuffer_manual_mode"]==3 and fields[("VDP1","FBCR")][1]==b"\x03" and fields[("VDP1","FBManualPending")][1]==b"\x00",
      "independent_vdp_vram_and_cpu_bank_zero":not any(vdp_vram) and not any(draw_fb),
    }
    result={"schema_version":1,"state":str(args.state.resolve()),"state_sha256":hashlib.sha256(stored).hexdigest(),
            "report_address":"0x002f1000","cpu_pc":f"0x{pc:08x}","report":report,"vdp_cpu_framebuffer_bank":draw_bank,
            "report_hex":{k:f"0x{v:08x}" for k,v in report.items()},"captured_registers":[f"0x{x:08x}" for x in regs],
            "checks":checks,"all_checks_passed":all(checks.values()),
            "meaning":"Original startup reached first ST-V BIOS dependency; this is not full game startup or gameplay."}
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps({"output":str(args.output),"cpu_pc":result["cpu_pc"],"phase":report["phase"],"error":report["error"],
                      "checks_passed":sum(checks.values()),"checks_total":len(checks),"all_checks_passed":result["all_checks_passed"],
                      "failed_checks":[k for k,v in checks.items() if not v]},indent=2))
    raise SystemExit(0 if all(checks.values()) else 3)


if __name__=="__main__":main()
