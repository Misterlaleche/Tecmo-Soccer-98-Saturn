#!/usr/bin/env python3
"""Reproduce the guarded timestamp-only 688 component; no disc is changed."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
sys.path.insert(0,str(ROOT/"native_cd_r03/boot_analysis/input_injection/edge_retention"))
from build_verify import elf

def sha(b): return hashlib.sha256(b).hexdigest()
def run(argv):
    r=subprocess.run(argv,cwd=HERE,capture_output=True,text=True)
    if r.returncode: raise RuntimeError(r.stdout+r.stderr)
    return r.stdout

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cc",default="cc")
    p.add_argument("--sh-cc",type=Path,default=ROOT/"cd_environment/sdk/joengine-2026.7/Compiler/LINUX/bin/sh-none-elf-gcc-8.2.0")
    p.add_argument("--build-dir",type=Path,default=Path("/tmp/twc-timing-begin"))
    p.add_argument("--bios",type=Path,default=ROOT/"native_cd_r03/private_stv_reference/epr-20091.ic8")
    p.add_argument("--epr",type=Path,default=ROOT/"intake_r02/recovered/epr20819.24")
    p.add_argument("--output",type=Path,default=HERE/"verification.json")
    a=p.parse_args();b=a.build_dir.resolve();b.mkdir(parents=True,exist_ok=True)
    host=[a.cc,"-DTWC_TIMING_BEGIN_HOST_TEST","-std=c99","-O2","-Wall","-Wextra","-Werror",
          "-I",str(HERE.parent),"twc_timing_begin.c","test_timing_begin.c",str(HERE.parent/"twc_native_backup.c"),"-o",str(b/"test_timing_begin")]
    run(host);host_result=json.loads(run([str(b/"test_timing_begin")]))
    flags=["-m2","-mb","-Os","-ffreestanding","-fno-builtin","-fno-common","-fno-pic",
           "-ffunction-sections","-fdata-sections","-fno-unwind-tables","-fno-asynchronous-unwind-tables","-Wall","-Wextra","-Werror"]
    compile_cmd=[str(a.sh_cc),*flags,"-S","twc_timing_begin.c","-o",str(b/"timing.s")];run(compile_cmd)
    assemble=[str(a.sh_cc),"-m2","-mb","-c",str(b/"timing.s"),"-o",str(b/"timing.o")];run(assemble)
    obj=(b/"timing.o").read_bytes();sections,_,undefined=elf(obj)
    if set(undefined)!={"_twc_trap_688","_twc_timing_clock","_twc_timing_backup_error"}: raise ValueError("Unexpected dependency")
    # Addresses below are only a link fixture; production aliases are symbolic.
    (b/"probe.ld").write_text("ENTRY(_twc_timing_begin)\nSECTIONS { . = 0x06002000; .text : { KEEP(*(.text*)) } .data : { *(.data*) } .bss : { *(.bss*) } _twc_timing_clock = 0x06003408; _twc_timing_backup_error = 0x06003900; _twc_trap_688 = 0x06001100; /DISCARD/ : { *(.comment) *(.note*) } }\n")
    link=[str(a.sh_cc),"-m2","-mb","-nostdlib","-Wl,--build-id=none","-Wl,-T,"+str(b/"probe.ld"),str(b/"timing.o"),"-o",str(b/"timing.elf")];run(link)
    linked=(b/"timing.elf").read_bytes();_,symbols,unresolved=elf(linked)
    bios_raw=a.bios.read_bytes()
    if sha(bios_raw)!="ac778ec04aaa4df296d30743536da3de31281f8ae5c94d7be433dcc84e25d85b": raise ValueError("Wrong audited Japan BIOS")
    bios=bytearray(bios_raw);bios[0::2],bios[1::2]=bios_raw[1::2],bios_raw[0::2]
    epr=a.epr.read_bytes()
    if sha(epr)!="01fffeb510af9b3d37ff0c702f91f12562096a091a81e8afe1cef30f5dec7f2c": raise ValueError("Wrong game EPR")
    checks={"host_contract":host_result["passed"],"zero_bss":sum(x["bytes"] for x in sections if x["nobits"])==0,
            "fully_resolved_probe_link":not unresolved,
            "bios_zero_command_clock_store":bios[0x387e:0x388c].hex()=="62a2420b0009913131cca0952102",
            "bios_player_timestamp_store":bios[0x391c:0x392c].hex()=="4b08925563a232cc430b3b2ca0452b02",
            "bios_common_tail_targets648":int.from_bytes(bios[0x39d0:0x39d4],"big")==0x06000648,
            "bios648_is_dirty_byte_setter":int.from_bytes(bios[0xc48:0xc4c],"big")==0x06001190 and bios[0x30590:0x30598].hex()=="e301d20b000b2230",
            "game_observed_command00_call":epr[0x589c:0x58a0].hex()=="430be400",
            "game_immediate_player1_command10_tail":epr[0x58b6:0x58c6].hex()=="63e2a002e41063e2e4114f26432b6ef6"}
    # The caller span includes both P1 and P2 branches before their shared tail.
    if not checks["game_immediate_player1_command10_tail"]:
        raise ValueError("Game begin call span changed: "+epr[0x58b6:0x58c6].hex())
    ranges={"bios688_zero_begin":[0x387e,0x388c],"bios688_player_begin":[0x391c,0x392c],
            "bios688_dispatch_tail":[0x39a6,0x39d4],"bios648_dirty":[0x30590,0x30598],"bios640_clock":[0x3744,0x3758]}
    provenance={"bios":{"filename":a.bios.name,"region":"Japan","raw_sha256":sha(bios_raw),
                          "cpu_order":"adjacent bytes swapped in each16-bit word",
                          "ranges":{n:{"raw_start":lo,"raw_end_exclusive":hi,"cpu_sha256":sha(bios[lo:hi])} for n,(lo,hi) in ranges.items()}},
                "game":{"sha256":sha(epr),"runtime_bias":"0x06000000","begin_call_span_sha256":sha(epr[0x5894:0x58dc]),
                        "observed_call_pc":"0x0600589c","observed_return_pc":"0x060058a0","next_player1_selector":"0x10"},
                "reference_adapter_sha256":sha((HERE.parent/"twc_native_backup.c").read_bytes())}
    (HERE/"source_provenance.json").write_text(json.dumps(provenance,indent=2)+"\n")
    result={"schema":1,"passed":all(checks.values()),"checks":checks,"host_contract":host_result,
            "native_code_and_literals_bytes":sum(x["bytes"] for x in sections if not x["nobits"]),"native_bss_bytes":0,
            "object_sections":sections,"undefined_object_symbols":undefined,"undefined_linked_symbols":unresolved,
            "host_command":host,"compile_command":compile_cmd,"assemble_command":assemble,"probe_link_command":link,
            "source_sha256":{n:sha((HERE/n).read_bytes()) for n in ["twc_timing_begin.c","twc_timing_begin.h","test_timing_begin.c"]},
            "object_sha256":sha(obj),"test_link_sha256":sha(linked),
            "aliases":{"_twc_timing_clock":"_twc_native_frame_state + 36","_twc_timing_backup_error":"_twc_native_backup_state + 548"},
            "binding":"private window +0x88 points to _twc_timing_begin; existing trap688 remains retained as fallback",
            "supported_commands":[0,16,17],"timestamp_offsets":[576,560,564],"dirty_offset":83,"slot_offset":80,
            "error_semantics":"Invalid slot sets existing last_error63c1 and traps; valid slot clears0 before dispatch. Unsupported selector then traps, without timestamp or dirty mutation.",
            "abi":"Normal SH C ABI; original R4/PR/SP preserved on tail trap; no return-value or T dependency in audited callers.",
            "native_execution_performed":False,"disc_modified":False,
            "limits":["Only begin selectors00/10/11 are implemented.01/20/21 still stop explicitly; no elapsed accumulation is claimed.",
                      "Probe aliases are link fixtures only. Production uses symbolic frame/backup offsets and the existing trap symbol.",
                      "Clock values retain canonical BIOS units; no conversion to seconds is assumed.",
                      "Integration adds binding code and must verify final resident bounds."]}
    a.output.write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps({"passed":result["passed"],"host":host_result,"native_bytes":result["native_code_and_literals_bytes"],"bss":0,"output":str(a.output)}))
    return 0 if result["passed"] else 1

if __name__=="__main__": raise SystemExit(main())
