#!/usr/bin/env python3
"""Independently verify a fresh native-boot START transaction from an actual MCA.

This verifier reads existing evidence only. It separates an accepted original
start from a later controlled service trap and makes no gameplay/audio claim.
Historical coin-only verification reports are never changed.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import sys

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
sys.path.insert(0,str(ROOT/"cd_environment"))
sys.path.insert(0,str(ROOT/"native_cd_r03"))
from read_state_memory import load_state,memory_bytes
from report_profile import decode_report

INPUT_NAMES=("magic poll_sequence credited_sequence last_error raw_port0 raw_port1 raw_port2 raw_port3 raw_port4 raw_port5 "
             "coins0 coins1 coins_processed credits_awarded starts0 starts1 continues0 continues1 "
             "dropped_notifications credit_limit credits remainder").split()
FRAME_NAMES=("pad_raw0 pad_raw1 pad_samples pad_busy pad_connected pad_unsupported pad_last_sf pad_last_sr "
             "frames clock_counter last_error private_commits").split()
REPORT_NAMES=("magic version bytes phase error trap_slot trap_return_pc trap_call_pc trap_sr trap_sp trap_gbr trap_vbr "
              "trap_r4 trap_r5 trap_r6 trap_r7 trap_r0 trap_r1 trap_r2 trap_r3 original_entry reset_enabled reset_calls "
              "reset_result config634_enabled fs_init_calls fs_ready ordinary_reads protected_reads completed_reads "
              "log_sequence last_destination last_size last_lba last_fnv1a32 last_caller preserved_retail_before "
              "preserved_retail_before_original copied_program_fnv1a32 window_address window_bytes window_seed").split()
EPR_SHA="01fffeb510af9b3d37ff0c702f91f12562096a091a81e8afe1cef30f5dec7f2c"

def sha(b): return hashlib.sha256(b).hexdigest()

def file_sha(p):
    h=hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda:f.read(1024*1024),b""): h.update(b)
    return h.hexdigest()

def evidence_path(run_dir,local_name,recorded):
    """Prefer the restored capture's local file; never mask a local mismatch."""
    local=run_dir/local_name
    if local.is_file(): return local
    old=Path(recorded)
    if old.is_file(): return old
    raise FileNotFoundError("Missing restored evidence file: "+str(local))

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("run_dir",type=Path)
    p.add_argument("--build-dir",type=Path,default=ROOT/"native_cd_r03/original_boot")
    p.add_argument("--epr",type=Path,default=ROOT/"intake_r02/recovered/epr20819.24")
    p.add_argument("--expect",action="append",default=[],metavar="COUNTER=VALUE",
                   help="Explicit absolute native counter or selected_players expectation; repeatable")
    p.add_argument("--expect-slot",type=lambda s:int(s,0))
    p.add_argument("--injector",type=Path,help="Optional exact historical preload binary for hash recheck")
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args(); receipt_path=a.run_dir/"run.json"
    receipt=json.loads(receipt_path.read_text())
    manifest_path=a.build_dir/"payload_manifest.json";m=json.loads(manifest_path.read_text());symbols=m["kernel_symbols"]
    states=list((a.run_dir/"emulator_state").rglob("*.mca"))
    if len(states)!=1: raise ValueError("Exactly one actual MCA is required")
    stored,_,fields,_=load_state(states[0]);_,ram=memory_bytes(fields,"WorkRAMH")
    def memory(address,size):
        off=address-0x06000000
        if off<0 or size<0 or off+size>len(ram): raise ValueError("Read outside HWRAM")
        return ram[off:off+size]
    def word(address): return int.from_bytes(memory(address,4),"big")
    def block(name,names):
        s=symbols[name]
        if name!="_twc_kernel_report" and s["bytes"]!=4*len(names): raise ValueError("Structure size changed")
        return dict(zip(names,struct.unpack(">"+str(len(names))+"I",memory(s["address"],4*len(names)))))
    inp=block("_twc_native_input_state",INPUT_NAMES)
    frame=block("_twc_native_frame_state",FRAME_NAMES)
    report,profile=decode_report(memory(symbols["_twc_kernel_report"]["address"],
                                       symbols["_twc_kernel_report"]["bytes"]),m)
    checks=[]
    def check(name,ok,detail=None): checks.append(dict(name=name,passed=bool(ok),detail=detail))
    check("fresh execution receipt, not a resumed transaction tally",
          not receipt.get("resume_requested") and not receipt.get("source_autosave_sha256"))
    check("actual state hash matches receipt",len(receipt["autosaves"])==1 and sha(stored)==receipt["autosaves"][0]["sha256"])
    check("clean emulator exit and unchanged executed inputs",receipt["exit_code"]==0 and receipt["inputs_unchanged_during_run"])
    image_record=next(x for x in receipt["input_images_before_run"] if x["role"]=="CUE-referenced emulator input")
    image_hash=file_sha(a.build_dir/"game.bin")
    check("frozen executed disc identity",image_hash==image_record["sha256"],image_hash)
    epr=a.epr.read_bytes()
    check("original EPR identity",len(epr)==0x100000 and sha(epr)==EPR_SHA==m["source_epr_sha256"])
    expected=bytearray(epr);source_patch_checks=[];live_patch_checks=[]
    for q in m["patches"]:
        off=q["raw_offset"];size=q["bytes"]
        original=bytes.fromhex(q["original_hex"]) if "original_hex" in q else q["original_be32"].to_bytes(4,"big")
        replacement=bytes.fromhex(q["replacement_hex"]) if "replacement_hex" in q else q["replacement_be32"].to_bytes(4,"big")
        source_patch_checks.append(len(original)==len(replacement)==size and bytes(expected[off:off+size])==original)
        expected[off:off+size]=replacement
        if off<0x764d0:
            live_patch_checks.append({"raw_offset":off,"kind":q["kind"],"passed":ram[off:off+size]==replacement})
    lo,hi=m["full_initialized_raw_span"]
    check("all source patch signatures and reconstructed full payload",all(source_patch_checks) and sha(expected[lo:hi])==m["program_sha256"],
          {"source_patches":len(source_patch_checks),"program_sha256":sha(expected[lo:hi])})
    check("all surviving initialized-code patches match actual RAM",bool(live_patch_checks) and all(x["passed"] for x in live_patch_checks),
          {"checked":len(live_patch_checks),"excluded_startup_cleared_clone_patches":len(m["patches"])-len(live_patch_checks),
           "failed":[x for x in live_patch_checks if not x["passed"]]})
    core_lo,core_hi=0x4000,0x5a670
    core={"raw_start":core_lo,"raw_end_exclusive":core_hi,"bytes":core_hi-core_lo,
          "expected_sha256":sha(expected[core_lo:core_hi]),"actual_sha256":sha(ram[core_lo:core_hi])}
    check("original game core matches source plus declared patches",core["expected_sha256"]==core["actual_sha256"],core)
    kernel=(a.build_dir/"build/kernel.bin").read_bytes();live_kernel=memory(0x06000d00,len(kernel))
    check("entire initialized resident matches frozen native code",sha(kernel)==m["kernel_sha256"] and live_kernel==kernel,
          {"bytes":len(kernel),"live_sha256":sha(live_kernel)})
    check("explicit enabled START-capable profile agrees with resident report",m.get("start_edge_latch_enabled")
          and report["version"] in (4,5) and report["bytes"]==208,profile)
    pending_address=symbols["_twc_pending_start_edges"]["address"]
    check("pending word aliases the versioned report field",pending_address==symbols["_twc_kernel_report"]["address"]+68
          and profile["pending_report_offset"]==68)
    start_patches=[x for x in m["patches"] if x["kind"]=="start_edge_snapshot_tail"]
    check("exact original snapshot tail hook",len(start_patches)==1 and start_patches[0]["raw_offset"]==0x44e6
          and start_patches[0]["replacement_hex"]=="d001402b0009"+symbols["_twc_start_edges_tail"]["address"].to_bytes(4,"big").hex())
    check("live private tick and start services point to native functions",word(0x06003d10)==symbols["_native_tick_service"]["address"]
          and word(0x06003d64)==symbols["_native_start_service"]["address"])
    terminal=report["phase"]==255
    pending=profile["pending_value"]
    check("pending mask valid when field is not a trap register",terminal or not (pending&~profile["pending_mask"]),
          "Terminal trap overwrote this field with R1; it is not pending input" if terminal else pending)
    check("native input and frame states valid without input error",inp["magic"]==0x54494e31 and inp["last_error"]==frame["last_error"]==0
          and inp["poll_sequence"]==inp["credited_sequence"]==frame["frames"] and frame["pad_samples"]>0)
    ledger=inp["credits_awarded"]-inp["starts0"]-inp["starts1"]
    check("credit ledger accounts exactly for accepted starts",ledger>=0 and inp["credits"]==ledger,
          {"awarded":inp["credits_awarded"],"starts0":inp["starts0"],"starts1":inp["starts1"],"credits":inp["credits"]})
    inj=receipt["input_injection"]
    log_path=evidence_path(a.run_dir,"input_events.jsonl",inj["log"])
    script_path=evidence_path(a.run_dir,"input_schedule.txt",inj["script"])
    records=[json.loads(line) for line in log_path.read_text().splitlines()];events=[x for x in records if x["type"]=="key_event"]
    script=[tuple(map(int,line.split())) for line in script_path.read_text().splitlines() if line.strip() and not line.lstrip().startswith("#")]
    injector=a.injector
    if injector is None:
        injector=next((q for q in [HERE/"build/libtwc_sdl_input.so",Path(inj["preload"])] if q.is_file()),None)
    injector_identity={"receipt_sha256":inj["preload_sha256"],"binary_rechecked":injector is not None,
                       "path":str(injector) if injector is not None else None,
                       "status":"rehashed current historical artifact" if injector is not None else "historical receipt identity only; binary not supplied"}
    if injector is not None: injector_identity["actual_sha256"]=file_sha(injector)
    check("event log/script match receipt; injector hash rechecked when available",
          file_sha(log_path)==inj["log_sha256"] and file_sha(script_path)==inj["script_sha256"]
          and (injector is None or injector_identity["actual_sha256"]==inj["preload_sha256"]),injector_identity)
    check("exact queued schedule with complete releases",sum(x["type"]=="injector_started" for x in records)==1
          and not any(x["type"]=="injector_error" for x in records)
          and [(x["scheduled_ms"],x["scancode"],x["down"]) for x in events]==script
          and all(x["push_result"]==1 and x["elapsed_ms"]>=x["scheduled_ms"] for x in events)
          and records[-1]["type"]=="script_complete" and records[-1]["all_scheduled_keys_released"])
    selected=int.from_bytes(memory(0x06097148,2),"big")
    actual=dict(inp,selected_players=selected);expectations=[]
    for item in a.expect:
        name,value=item.split("=",1)
        if name not in actual: raise ValueError("Unknown expected counter: "+name)
        expected_value=int(value,0)
        expectations.append(dict(name=name,expected=expected_value,actual=actual[name],passed=actual[name]==expected_value))
    if a.expect_slot is not None:
        expectations.append(dict(name="controlled_terminal_slot",expected=a.expect_slot,actual=report["trap_slot"],
                                 passed=terminal and report["error"]==0 and report["trap_slot"]==a.expect_slot
                                 and report["trap_return_pc"]==report["trap_call_pc"]+4))
    integrity=all(x["passed"] for x in checks);accepted=integrity and inp["starts0"]+inp["starts1"]>0
    result={"schema":1,"passed":accepted and all(x["passed"] for x in expectations),"integrity_passed":integrity,
            "accepted_start_observed":accepted,"expected_counts_passed":all(x["passed"] for x in expectations),
            "checks":checks,"expectations":expectations,"state_sha256":sha(stored),"receipt_sha256":file_sha(receipt_path),
            "manifest_sha256":file_sha(manifest_path),"executed_disc_sha256":image_hash,"kernel_sha256":sha(live_kernel),
            "core":core,"source_patch_count":len(m["patches"]),"live_patch_count":len(live_patch_checks),
            "input":inp,"frame":frame,"report":report,"host_events":events,"selected_players":selected,
            "injector_identity":injector_identity,"resolved_log":str(log_path),"resolved_schedule":str(script_path),
            "report_profile":profile,"pending_start_edges":profile["observations"].get("pending_start_edges"),
            "pending_action_edges":profile["observations"].get("pending_action_edges"),
            "pending_field_scope":profile["pending_field_scope"],
            "private_published_credit":memory(0x06003e40,1)[0],
            "publication_note":"Original start contract publishes before decrement; the next tick refreshes the publication, so an immediate trap may leave it one credit behind the ledger.",
            "terminal_boundary":{"present":terminal,"slot":report["trap_slot"],"error":report["error"],
                                 "call_pc":report["trap_call_pc"],"return_pc":report["trap_return_pc"],
                                 "args_r4_r7":[report["trap_r"+str(i)] for i in range(4,8)]},
            "scope":"Observed native credit/start transaction, with original selected-player state and independent code/image checks. A later controlled trap is reported separately from acceptance.",
            "limits":["No match gameplay, audible audio, or physical Saturn result is established.",
                      "This fresh-run verifier uses absolute source-initialized counters and rejects declared resumed runs.",
                      "All declared source patches are reconstructed; only surviving initialized-code patches can be checked in live RAM after original BSS clearing.",
                      "Restored log and schedule files are preferred locally and hash-checked. If the historical injector binary is absent, only its receipt identity is recorded; use --injector to require a binary recheck.",
                      "No emulator, controller event or memory write is performed by this verifier."]}
    a.output.write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps({"passed":result["passed"],"integrity_checks":len(checks),"accepted_start":accepted,
                      "starts":[inp["starts0"],inp["starts1"]],"credits":inp["credits"],"selected_players":selected,
                      "terminal_slot":hex(report["trap_slot"]),"failed":[x["name"] for x in checks+expectations if not x["passed"]],
                      "output":str(a.output)}))
    return 0 if result["passed"] else 1

if __name__=="__main__": raise SystemExit(main())
