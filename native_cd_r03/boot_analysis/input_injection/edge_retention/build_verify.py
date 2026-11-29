#!/usr/bin/env python3
"""Build the bounded START adapter and check its ABI; never edit a game image."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import subprocess

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
EPR_SHA256="01fffeb510af9b3d37ff0c702f91f12562096a091a81e8afe1cef30f5dec7f2c"

def sha(data): return hashlib.sha256(data).hexdigest()

def run(command):
    p=subprocess.run(command,cwd=HERE,capture_output=True,text=True)
    if p.returncode: raise RuntimeError(p.stdout+p.stderr)
    return p.stdout

def elf(data):
    if data[:7]!=b"\x7fELF\x01\x02\x01": raise ValueError("Expected BE32 ELF")
    h=struct.unpack_from(">16sHHIIIIIHHHHHH",data)
    if h[2]!=42: raise ValueError("Expected SuperH ELF")
    rows=[struct.unpack_from(">10I",data,h[6]+i*h[11]) for i in range(h[12])]
    st=rows[h[13]]; names=data[st[4]:st[4]+st[5]]
    sections=[]; symbols={}; undefined=[]
    for r in rows:
        name=names[r[0]:].split(b"\0",1)[0].decode()
        if r[2]&2:
            sections.append({"name":name,"bytes":r[5],"address":r[3],
                             "offset":r[4],"nobits":r[1]==8})
        if r[1]==2:
            strings=rows[r[6]]; snames=data[strings[4]:strings[4]+strings[5]]
            for p in range(r[4],r[4]+r[5],r[9]):
                n,v,size,_,_,idx=struct.unpack_from(">IIIBBH",data,p)
                if not n: continue
                n=snames[n:].split(b"\0",1)[0].decode()
                if idx==0: undefined.append(n)
                else: symbols[n]={"address":v,"bytes":size}
    return sections,symbols,undefined

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cc",default="cc")
    p.add_argument("--sh-cc",type=Path,default=ROOT/"cd_environment/sdk/joengine-2026.7/Compiler/LINUX/bin/sh-none-elf-gcc-8.2.0")
    p.add_argument("--epr",type=Path,default=ROOT/"intake_r02/recovered/epr20819.24")
    p.add_argument("--build-dir",type=Path,default=HERE/"build")
    p.add_argument("--output",type=Path,default=HERE/"verification.json")
    a=p.parse_args(); build=a.build_dir.resolve(); build.mkdir(parents=True,exist_ok=True)
    native=HERE.parents[1]/"native_input"
    host=[a.cc,"-DTWC_START_EDGES_HOST_TEST","-std=c99","-O2","-Wall","-Wextra","-Werror",
          "-I",str(native),"twc_start_edges.c","test_start_edges.c",str(native/"twc_native_input.c"),
          "-o",str(build/"test_start_edges")]
    run(host); host_result=json.loads(run([str(build/"test_start_edges")]))
    flags=["-m2","-mb","-Os","-ffreestanding","-fno-builtin","-fno-common","-fno-pic",
           "-ffunction-sections","-fdata-sections","-fno-unwind-tables","-fno-asynchronous-unwind-tables",
           "-Wall","-Wextra","-Werror"]
    compile_cmd=[str(a.sh_cc),*flags,"-S","twc_start_edges.c","-o",str(build/"twc_start_edges_generated.s")]
    run(compile_cmd)
    combined=(build/"twc_start_edges_generated.s").read_text()+"\n"+(HERE/"twc_start_edges_tail.s").read_text()
    (build/"twc_start_edges_combined.s").write_text(combined)
    assemble=[str(a.sh_cc),"-m2","-mb","-c",str(build/"twc_start_edges_combined.s"),"-o",str(build/"twc_start_edges.o")]
    run(assemble)
    obj=(build/"twc_start_edges.o").read_bytes(); sections,_,undefined=elf(obj)
    if undefined!=["_twc_pending_start_edges"]: raise ValueError("Unexpected external dependency")
    # This test link only measures authored code; it is not an executable game.
    (build/"probe.ld").write_text("ENTRY(_twc_start_edges_latch)\nSECTIONS { . = 0x06003000; .text : { KEEP(*(.text*)) } .data : { *(.data*) } .bss : { *(.bss*) } _twc_pending_start_edges = 0x06003130; /DISCARD/ : { *(.comment) *(.note*) } }\n")
    link=[str(a.sh_cc),"-m2","-mb","-nostdlib","-Wl,--build-id=none","-Wl,-T,"+str(build/"probe.ld"),
          str(build/"twc_start_edges.o"),"-o",str(build/"twc_start_edges.elf")]
    run(link)
    linked=(build/"twc_start_edges.elf").read_bytes(); linked_sections,symbols,undefined_linked=elf(linked)
    def code(address,size):
        for s in linked_sections:
            if not s["nobits"] and s["address"]<=address and address+size<=s["address"]+s["bytes"]:
                q=s["offset"]+address-s["address"]
                return linked[q:q+size]
        raise ValueError("Code outside authored link")
    tail=symbols["_twc_start_edges_tail"]; tail_bytes=code(tail["address"],tail["bytes"])
    branch=int.from_bytes(tail_bytes[8:10],"big"); displacement=branch&0xfff
    if displacement&0x800: displacement-=0x1000
    branch_target=tail["address"]+12+2*displacement
    raw=a.epr.read_bytes()
    if len(raw)!=0x100000 or sha(raw)!=EPR_SHA256: raise ValueError("Program identity mismatch")
    original=raw[0x44e6:0x44f0]
    if original.hex()!="6bf66cf66df6000b6ef6": raise ValueError("Original epilogue changed")
    checks={
        "host_contract":host_result["passed"],"zero_native_bss":sum(s["bytes"] for s in sections if s["nobits"])==0,
        "fully_resolved_test_link":not undefined_linked,
        "tail_replays_original_four_pops":tail_bytes[:8].hex()=="6bf66cf66df66ef6",
        "tail_is_12_bytes_with_nop_delay":len(tail_bytes)==12 and tail_bytes[10:]==b"\x00\x09",
        "tail_branch_reaches_consumer":branch>>12==0xa and branch_target==symbols["_twc_start_edges_consume"]["address"],
        "game_literal_alignment":((0x060044e6+4)&~3)+4==0x060044ec,
        "two_known_call_sites":raw[0x418e:0x4192].hex()=="b1290009" and raw[0x41c8:0x41cc].hex()=="b10c0009",
    }
    ranges={"snapshot_leaf":[0x43e4,0x44f0],"mainloop_order":[0x417c,0x4192],
            "second_snapshot_caller":[0x41c6,0x41f2],"start_consumer":[0x8a9e,0x8b92],
            "intro_start_poll":[0x6a9a,0x6ac0],"intro_resume_predicate":[0x6b18,0x6b24]}
    provenance={"epr_sha256":sha(raw),"epr_sha1":hashlib.sha1(raw).hexdigest(),"runtime_bias":"0x06000000",
                "source_ranges":{k:{"raw_start":lo,"raw_end_exclusive":hi,"sha256":sha(raw[lo:hi])} for k,(lo,hi) in ranges.items()},
                "source_files_sha256":{str(f.relative_to(ROOT)):sha(f.read_bytes()) for f in [native/"twc_native_input.c",ROOT/"native_cd_r03/asset_tools/stv_services/twc_pad.c",ROOT/"native_cd_r03/asset_tools/stv_services/twc_stv_bridge.c"]}}
    (HERE/"source_provenance.json").write_text(json.dumps(provenance,indent=2)+"\n")
    result={"schema":1,"passed":all(checks.values()),"checks":checks,"host_contract":host_result,
            "native_code_and_literals_bytes":sum(s["bytes"] for s in sections if not s["nobits"]),"native_bss_bytes":0,
            "object_sections":sections,"native_symbols":symbols,"undefined_object_symbols":["_twc_pending_start_edges"],
            "undefined_linked_symbols":undefined_linked,"host_command":host,"compile_to_assembly_command":compile_cmd,
            "assembly_combination":"generated C assembly + newline + twc_start_edges_tail.s; same consume section enables local BRA",
            "assemble_command":assemble,"test_link_command":link,
            "patch_contract":{"raw_offset":0x44e6,"runtime_address":"0x060044e6","bytes":10,
                              "original_hex":original.hex(),"original_sha256":sha(original),
                              "replacement":"d001402b0009 + BE32(_twc_start_edges_tail)","literal_address":"0x060044ec",
                              "remaining_pops":[11,12,13,14],"tail_bytes":12},
            "pending_contract":{"linker_alias":"_twc_pending_start_edges = _twc_kernel_report + 68",
                                "valid_bits":"0x10=P1 START,0x20=P2 START","initial_value":0,
                                "normal_report_profile":"explicit START-latch profile/version; terminal traps can overwrite this field"},
            "source_sha256":{f:sha((HERE/f).read_bytes()) for f in ["twc_start_edges.c","twc_start_edges.h","twc_start_edges_tail.s","test_start_edges.c"]},
            "object_sha256":sha(obj),"linked_test_sha256":sha(linked),
            "game_or_disc_modified":False,"native_emulator_or_hardware_execution":False,
            "regression_evidence":{"old_or_only_consumer":"new delayed-SGL-replay case failed by assertion before the START-mask replacement",
                                   "corrected_consumer":"all host cases pass"},
            "limits":["Final resident growth includes caller and report changes, measured by the integration owner.",
                      "Same-player multiple presses between snapshots coalesce to one bit; this is not an unbounded event queue.",
                      "Only START is retained. Original A/B/C/direction history and coin handling are untouched.",
                      "Producer must run exactly once after a successful native bridge tick, never on a stale private press word.",
                      "Consumer clears legacy START output to prevent the same physical transition arriving again through delayed SGL.",
                      "A real accepted game start still requires an emulator or hardware capture."]}
    a.output.write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps({"passed":result["passed"],"host":host_result,"native_bytes":result["native_code_and_literals_bytes"],
                      "bss":0,"output":str(a.output)}))
    return 0 if result["passed"] else 1

if __name__=="__main__": raise SystemExit(main())
