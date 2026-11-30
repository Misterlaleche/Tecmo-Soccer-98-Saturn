"""Exact-source preimage audit for content-checked SE06 reuse. Linking/execution are verified separately."""
from pathlib import Path
import argparse
import hashlib
import json
import struct

HERE = Path(__file__).resolve().parent
SOURCE_SHA = "01fffeb510af9b3d37ff0c702f91f12562096a091a81e8afe1cef30f5dec7f2c"
SPANS = [("native_audio_dispatch_and_profile6",0x9884,0x99aa),
         ("native_audio_literals",0x99d4,0x9a40),
         ("profile6_driver_map",0x6519b,0x651ad),
         ("native_audio_reset_and_DMA_wait",0x5d450,0x5d560),
         ("native_audio_reset_literals",0x5d5d0,0x5d61c),
         ("original_DMA_copy_fill_and_wait",0x5d2a8,0x5d3dc),
         ("selector_sound_profile6",0x8412,0x8418),
         ("view_sound_profile6",0x8704,0x870c),
         ("ring_buffer_size",0x6487c,0x64880),
         ("ring_buffer_base",0x64e9c,0x64ea0)]
RESET_SPANS = [(0x25a05d70,0x25a0b000),(0x25a78000,0x25a80000),
               (0x25a00000,0x25a05d70),(0x25a0a000,0x25a0a012),
               (0x25a004e0,0x25a00741)]
SOURCE_ASSETS = {
    "SE_06.BIN": (418364,"bf3cde9260c23f44447f22055944085ed06decff927c286a771dd839780c4342"),
    "SE_06.SEQ": (688,"3611c2a0ced3ecec20a81b2c0987c06fb56e876647708345b2f7b8c8844e9efc"),
    "SG_DRV.DAT": (23920,"5e7f7b6b2275afaffe351267fbd382a949b12250a6feabfb36f53b030b2d3000")}


def fnv(data):
    value = 2166136261
    for byte in data:
        value = ((value ^ byte) * 16777619) & 0xffffffff
    return value


def audit_audio_reuse(epr, assets, contract=None):
    if contract is None:
        contract=json.loads((HERE/"contracts/audio_reuse.json").read_text())
    digest=lambda data:hashlib.sha256(data).hexdigest()
    if len(epr)!=0x100000 or digest(epr)!=SOURCE_SHA or contract["source_epr_sha256"]!=SOURCE_SHA:
        raise ValueError("Audio reuse requires the verified original program")
    if [(r["name"],r["raw_offset"],r["raw_offset"]+r["bytes"]) for r in contract["guards"]]!=SPANS:
        raise ValueError("Native sound initialization guards changed")
    for row in contract["guards"]:
        data=epr[row["raw_offset"]:row["raw_offset"]+row["bytes"]]
        if data.hex()!=row["expected_hex"] or digest(data)!=row["sha256"]:
            raise ValueError("Sound initialization preimage changed: "+row["name"])
    for name,(size,expected) in SOURCE_ASSETS.items():
        if name not in assets or len(assets[name])!=size or digest(assets[name])!=expected:
            raise ValueError("Original audio asset differs: "+name)
    request=contract["request"]
    if (request["name"],request["kind"],request["caller"],request["destination"],request["file_bytes"],
        request["sha256"],request["full_fnv1a32"])!=("SE_06.BIN",1,0x06009994,0x25a0b000,418364,
                                                  SOURCE_ASSETS["SE_06.BIN"][1],0x78ab7ea1):
        raise ValueError("Audio reuse request scope was broadened")
    bank=assets["SE_06.BIN"];sequence=assets["SE_06.SEQ"]
    prefix_bytes=struct.unpack_from(">I",epr,0x9a18)[0]
    base=struct.unpack_from(">I",epr,0x9a34)[0]
    seq_bytes=struct.unpack_from(">H",epr,0x99de)[0]
    if prefix_bytes!=418362 or base!=0x25a0b000 or seq_bytes!=688:
        raise ValueError("Original audio extent is not the audited profile6")
    if epr[0x6519b:0x651ad]!=struct.pack(">4IH",0xb000,prefix_bytes,0x1007123a,seq_bytes,0xffff):
        raise ValueError("Driver profile map changed")
    b=contract["bank"]
    if (b["prefix_bytes"],b["prefix_fnv1a32"],b["prefix_end"],b["file_end"],b["padding_bytes"],b["tail_hex"]
            )!=(418362,0x49bf93fb,0x25a7123a,0x25a7123c,2,"ff37"):
        raise ValueError("Audio prefix or padding reconstruction changed")
    if fnv(bank[:prefix_bytes])!=b["prefix_fnv1a32"] or bank[prefix_bytes:].hex()!=b["tail_hex"]:
        raise ValueError("Prefix hash or trailing bytes do not match the source")
    seq=contract["sequence"]
    if (seq["name"],seq["destination"],seq["bytes"],seq["end"],seq["overlapping_bytes"],seq["overlap_hex"],
        seq["sha256"],seq["fnv1a32"])!=("SE_06.SEQ",base+prefix_bytes,688,0x25a714ea,2,"0008",
                                      SOURCE_ASSETS["SE_06.SEQ"][1],0x8ba61b5b):
        raise ValueError("Native sequence overlap changed")
    if sequence[:2]!=bytes.fromhex("0008") or fnv(bank)!=0x78ab7ea1 or fnv(sequence)!=0x8ba61b5b:
        raise ValueError("Full source hash differs")
    if [(r["start"],r["end"]) for r in contract["reset_SH2_RAM_writes"]]!=RESET_SPANS:
        raise ValueError("Native reset write envelopes changed")
    if (struct.unpack_from(">H",epr,0x98ba)[0]!=len(assets["SG_DRV.DAT"])
            or struct.unpack_from(">I",epr,0x5d5d8)[0]!=0xb000
            or struct.unpack_from(">I",epr,0x64e9c)[0]!=0x25a78000
            or struct.unpack_from(">I",epr,0x6487c)[0]!=0x8000):
        raise ValueError("Native reset writes are not bounded by the source constants")
    if any(lo<base+prefix_bytes and hi>base for lo,hi in RESET_SPANS):
        raise ValueError("An original reset write overlaps the sample prefix")
    fp=contract["fingerprint"]
    if (fp["offset"],fp["bytes"],fp["expected_be32"])!=(12,4,0x008e00b2):
        raise ValueError("Cold-bank fingerprint changed")
    names=["SE_00.BIN","SE_03.BIN","SE_04.BIN","SE_05.BIN","SE_06.BIN","SE_07.BIN"]
    if [r["name"] for r in contract["other_banks"]]!=names:
        raise ValueError("Original audio bank inventory differs")
    for row in contract["other_banks"]:
        data=assets[row["name"]]
        word=struct.unpack_from(">I",data,12)[0]
        if (len(data)!=row["bytes"] or digest(data)!=row["sha256"] or word!=row["fingerprint_be32"]
                or (row["name"]!="SE_06.BIN" and word==fp["expected_be32"])):
            raise ValueError("Other bank can no longer be rejected by the primary fingerprint")
    preserved=contract["preserved"]
    if (preserved["new_resident_state_bytes"]!=0 or preserved["new_sample_buffer_bytes"]!=0
            or preserved["common_full_destination_fnv"]!=0x78ab7ea1
            or not preserved["common_IO_failure_and_RTC_accounting"]):
        raise ValueError("Reuse proposal changes a required ownership/validation property")
    return {"schema":1,"passed":True,"integrated":False,"source_epr_sha256":SOURCE_SHA,
            "guards_checked":len(SPANS),"request":request,"prefix_bytes":prefix_bytes,
            "prefix_fnv1a32":b["prefix_fnv1a32"],"full_fnv1a32":fnv(bank),
            "after_sequence_fnv1a32":fnv(bank[:prefix_bytes]+sequence[:2]),
            "overlapping_bytes":len(bank)-prefix_bytes,"fingerprint_be32":fp["expected_be32"],
            "other_bank_names":[n for n in names if n!="SE_06.BIN"],
            "reset_SH2_RAM_writes":contract["reset_SH2_RAM_writes"],
            "limitations":contract["limitations"]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=HERE.parents[2])
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    folder = args.repo / "native_cd_r03/assets/filesystem"
    assets = {p.name: p.read_bytes() for p in folder.glob("SE_*")}
    assets["SG_DRV.DAT"] = (folder / "SG_DRV.DAT").read_bytes()
    result = audit_audio_reuse((args.repo / "intake_r02/recovered/epr20819.24").read_bytes(), assets)
    rendered = json.dumps(result, indent=2) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered)
    else:
        print(rendered, end="")
