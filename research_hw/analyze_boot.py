#!/usr/bin/env python3
"""Regenerate the compact static boot audit. No CPU/game emulation is performed."""
from pathlib import Path
import json
from audit_rom import ROOT, hashes, disassemble

def u32(b,o): return int.from_bytes(b[o:o+4],"big")
def hx(x): return f"0x{x:08x}"
def main():
    p=ROOT/"recovered/epr20819.24"; game=p.read_bytes()
    q=ROOT/"recovered/epr-17952a.ic8"; raw_bios=q.read_bytes()
    bios=bytearray(raw_bios);bios[0::2]=raw_bios[1::2];bios[1::2]=raw_bios[0::2]
    assert hashes(game)["sha1"]=="f66cc955181720661a0334fe67fa5750ddf9758b"
    assert hashes(raw_bios)["sha1"]=="eaf1c3e5d602e1139d2090a78d7e19f04f916794"
    assert game[0x100:0x108].hex()=="9001002300090cfa"
    assert game[0xf00:0xf0a].hex()=="d102c7036112412b0009"
    assert game[0xf20:0xf30].hex()=="22008000060040000003e00006004000"
    assert u32(bios,0xc94)==0x4500
    assert game[0x62b24:0x62b2a].hex()=="d112c7032102"
    source,dest,count,entry=[u32(game,o) for o in range(0xf20,0xf30,4)]
    raw_start=(source-0x22000000)//2
    size=count*4
    bss=u32(game,0x403c)
    header={
      "signature":game[:16].decode("ascii"),"maker":game[0x10:0x20].decode("ascii").rstrip(),
      "product_field":game[0x20:0x2a].decode("ascii").rstrip(),
      "version":game[0x2a:0x30].decode("ascii"),"date":game[0x30:0x38].decode("ascii"),
      "media_field":game[0x38:0x40].decode("ascii").rstrip(),
      "regions":game[0x40:0x50].decode("ascii").rstrip(),
      "title_fields":[game[o:o+16].decode("ascii").rstrip() for o in [0x60,0x70,0x80]],
      "boot_header_bytes":u32(game,0xe0),"master_stack":hx(u32(game,0xe8)),"slave_stack":hx(u32(game,0xec)),
      "uninterpreted_c0_df_hex":game[0xc0:0xe0].hex(),"uninterpreted_f0_ff_hex":game[0xf0:0x100].hex()
    }
    descriptors=[]
    for idx in range(3):
      off=0xf10+idx*16
      values=[u32(game,o) for o in range(off,off+16,4)]
      descriptors.append({"index":idx,"raw_offset":hx(off),"raw_hex":game[off:off+16].hex(),"source":hx(values[0]),"destination":hx(values[1]),"length_longwords":values[2],"length_bytes":values[2]*4,"entry":hx(values[3]),"role":{0:"zero descriptor",1:"normal game",2:"alternate/test path"}[idx]})
    result={
      "schema_version":1,"method":"Static inspection of verified user-supplied program and USA ST-V BIOS; no game or CPU emulation executed.",
      "sources":{"program":{"path":"recovered/epr20819.24",**hashes(game)},"bios":{"path":"recovered/epr-17952a.ic8",**hashes(raw_bios),"cpu_view_transform":"swap adjacent bytes, per MAME ROM_LOAD16_WORD_SWAP_BIOS"}},
      "archive_audit":"actual_rom_audit.json",
      "header":header,
      "boot_staging":{"ram_start":"0x06004000","ram_end_exclusive":"0x06005000","size_bytes":u32(game,0xe0),"initial_entry":"0x06004100","evidence_bios_cpu_offsets":["0x0000471a-0x0000475a","0x0000470e-0x00004718"],"note":"Staged header is subsequently overwritten by the game program load."},
      "header_control_flow":{"raw_entry":"0x00000100","first_signature":game[0x100:0x108].hex(),"braf_target_raw":"0x00000e00","region_branch_offsets":[hx(o) for o in range(0xe00,0xf00,0x20)],"final_stub_raw":"0x00000f00","final_stub_runtime":"0x06004f00","loader_slot":"0x06000694","table_pointer_raw":"0x00000f10","table_pointer_runtime":"0x06004f10"},
      "bios_loader":{"service_slot":"0x06000694","service_rom_value":"0x00004500","service_pointer_rom_offset":"0x00000c94","service_table_copy":{"descriptor_rom_offset":"0x000004c0","source":"0x00000600","destination":"0x06000000","length_longwords":0x1c0,"length_bytes":0x700},"selector_byte":"0x06000656","descriptor_stride_bytes":16,"normal_selector_evidence":"BIOS CPU 0x32b6 loads 1, 0x32ba loads selector address, 0x32be stores byte.","alternate_selector_evidence":"BIOS CPU 0x4254-0x425c writes 2 and branches to loader with table pointer 0x06004f10.","copy_function":"0x00004526","copy_length_units":"32-bit longwords","odd_lane_copy_evidence":"BIOS CPU 0x4536 doubles count; loop 0x4538-0x4546 reads two 16-bit bus words and writes their low bytes per iteration."},
      "descriptors":descriptors,
      "normal_program_load":{"source_uncached_bus":hx(source),"source_physical_bus":hx(source&0x1fffffff),"raw_start":hx(raw_start),"raw_end_exclusive":hx(raw_start+size),"ram_start":hx(dest),"ram_end_exclusive":hx(dest+size),"length_bytes":size,"length_longwords":count,"entry":hx(entry),"mapping":"For this normal-program segment, runtime address = raw program file offset + 0x06000000.","loaded_segment_sha256":hashes(game[raw_start:raw_start+size])["sha256"]},
      "master_startup":{"entry":"0x06004000","entry_signature":game[0x4000:0x4014].hex(),"zero_interval":{"start":hx(bss),"end_exclusive":hx(u32(game,0x4040)),"length_bytes":u32(game,0x4040)-bss},"vdp1_zero_interval":{"start":"0x05c00000","end_exclusive":"0x05cc0000","length_bytes":0xc0000},"bios_indirect_call_slot":"0x06000628","trampoline":"0x060540a4","game_main":"0x06004108","stack_pointer_source":"0x06064e7c","stack_value":hx(u32(game,0x64e7c)),"gbr":"0x060ffc00","note":"The upper loaded program interval from 0x060764d0 onward is cleared before main, so loaded bytes are not all persistent code/data. BIOS slot call behavior remains a runtime dependency."},
      "slave_startup":{"initializer":"0x06062b14","entry_slot":"0x06000250","entry":"0x06062b34","store_instruction":"0x06062b28","store_signature":game[0x62b24:0x62b2a].hex(),"stack_pointer_source":"0x06064e80","stack_value":hx(u32(game,0x64e80)),"dispatch_pointer":"0x26062b7c","next_worker":"0x06062b88","evidence":"Game 0x06062b24-0x06062b28 installs its entry; supplied BIOS CPU 0x31b0-0x31b6 loads and jumps through this slot. Game code at 0x0605412a-0x0605412e installs next_worker into the dispatch pointer's cached alias.","note":"Addresses identified from actual stores and control flow, not inferred from MAME DRC speedup sites."},
      "unknowns":["No emulation or hardware execution was performed.","The fifth data ROM remains truncated/unverified; full asset/protection coverage is unavailable.","Full ST-V BIOS API behavior, exception/interrupt setup, all SH-2/SCU DMA uses, timing, and bank/stream working sets are not fully traced.","The alternate/test descriptor crosses cartridge layout boundaries; this audit does not describe it as one contiguous raw-file copy.","Header fields at 0xc0-0xdf and 0xf0-0xff are recorded without guessed meanings.","Native Saturn or SAROO boot feasibility is not established by this static audit."],
      "disassembler":{"upstream":"mamedev/mame","commit":"dc524e15acfddf13d94455a0c59e7a8ae36ee228","source":"src/devices/cpu/sh/sh_dasm.cpp","source_blob_sha":"016d3022708993e81f2914de43b7783399687ebb","mode":"SH-2","build":"g++ -std=c++17 -O2 -Wall -Wextra -Wno-unused-parameter dasm/main.cpp dasm/sh_dasm.cpp -o dasm/sh2_dasm"}
    }
    (ROOT/"boot_analysis.json").write_text(json.dumps(result,indent=2)+"\n")
    selections=[("PROGRAM STAGED HEADER",game,0x06004000,[(0x100,0x108),(0xe00,0xe04),(0xee0,0xee4),(0xf00,0xf10)]),("PROGRAM NORMAL RUNTIME",game,0x06000000,[(0x4000,0x403a),(0x540a4,0x540c4),(0x62b14,0x62b66)]),("USA BIOS CPU VIEW",bios,0,[(0x288,0x29a),(0xd10,0xd24),(0x32b4,0x32c0),(0x4254,0x425e),(0x4500,0x455e),(0x4704,0x471a),(0x4726,0x475c),(0x31a0,0x31b8)])]
    text=["Static selected disassembly; literal-pool/data rows are not asserted reachable. No execution.\n"]
    for label,data,base,ranges in selections:
      text.append("\n"+label+"\n")
      for lo,hi in ranges:
        for r in disassemble(data,lo,hi,base):
          ann=f" ; [{r['literal_address']:08x}]={r['literal_value']:08x}" if "literal_value" in r else ""
          text.append(f"{r['file_offset']:06x} | {r['pc']:08x}: {r['opcode']} {r['assembly']}{ann}")
    (ROOT/"boot_disassembly.txt").write_text("\n".join(text)+"\n")
    print(json.dumps({"saved":["boot_analysis.json","boot_disassembly.txt"],"normal_program_load":result["normal_program_load"],"slave_entry":result["slave_startup"]["entry"]},indent=2))
if __name__=="__main__":main()

