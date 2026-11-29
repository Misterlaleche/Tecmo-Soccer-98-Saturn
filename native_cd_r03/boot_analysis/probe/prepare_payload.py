#!/usr/bin/env python3
"""Build private original-entry payloads from a hash-verified user EPROM.

Exactly one pointer literal is changed. No original instruction is replaced.
No BIOS bytes are included. Output stays within this probe directory.
"""
from pathlib import Path
import argparse
import binascii
import hashlib
import json

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
PROGRAM_START = 0x4000
PROGRAM_END = 0x764d0
PATCH_OFFSET = 0x404c
OLD_LITERAL = 0x06000628
PRIVATE_SLOT = 0x002f10fc


def hashes(data):
    return {"bytes":len(data),"crc32":f"{binascii.crc32(data)&0xffffffff:08x}",
            "sha1":hashlib.sha1(data).hexdigest(),"sha256":hashlib.sha256(data).hexdigest()}


def fnv(data):
    h=0x811c9dc5
    for b in data: h=((h^b)*0x01000193)&0xffffffff
    return h


def prepared_program(epr):
    h=hashes(epr)
    if (h["bytes"],h["crc32"],h["sha1"]) != (1048576,"d930dfc8","f66cc955181720661a0334fe67fa5750ddf9758b"):
        raise ValueError("Wrong EPROM identity; refusing payload generation")
    if epr[0x4000:0x400c].hex()!="4f22d50ed60e35628d04e400":
        raise ValueError("Original startup signature mismatch")
    if epr[0x402a:0x4032].hex()!="d2086322430b0009":
        raise ValueError("Original first-service call signature mismatch")
    if int.from_bytes(epr[PATCH_OFFSET:PATCH_OFFSET+4],"big")!=OLD_LITERAL:
        raise ValueError("Original service literal mismatch")
    original=epr[PROGRAM_START:PROGRAM_END]
    patched=bytearray(original)
    p=PATCH_OFFSET-PROGRAM_START
    patched[p:p+4]=PRIVATE_SLOT.to_bytes(4,"big")
    if patched[:p]!=original[:p] or patched[p+4:]!=original[p+4:]:
        raise AssertionError("Unexpected mutation outside pointer literal")
    return original,bytes(patched)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--epr",type=Path,default=ROOT/"intake_r02/recovered/epr20819.24")
    ap.add_argument("--transition",type=Path,default=HERE/"build/transition.bin")
    args=ap.parse_args()
    epr=args.epr.read_bytes()
    original,patched=prepared_program(epr)
    transfer=args.transition.read_bytes()
    if len(transfer)!=0x504 or transfer[0x500:0x504].hex()!="affe0009" or transfer[0x200:0x202].hex()!="2f76":
        raise ValueError("Unexpected transition layout or trap signature")
    cd=HERE/"cd";cd.mkdir(exist_ok=True)
    (cd/"PROGRAM.BIN").write_bytes(patched)
    (cd/"TRANSFER.BIN").write_bytes(transfer)
    for name in ("ABS.TXT","BIB.TXT","CPY.TXT"):
        (cd/name).write_text("TWC98 original startup boundary probe. Private verified input. Not a playable game.\n")
    (HERE/"payload_generated.h").write_text(
        "/* Generated from verified input and linked transition; do not hand edit. */\n"
        f"#define TWC_PROGRAM_BYTES {len(patched)}u\n#define TWC_PROGRAM_FNV 0x{fnv(patched):08x}u\n"
        f"#define TWC_TRANSITION_BYTES {len(transfer)}u\n#define TWC_TRANSITION_FNV 0x{fnv(transfer):08x}u\n")
    report={
      "schema_version":1,"purpose":"Original-entry boundary probe, not full game startup",
      "source_epr":hashes(epr),"original_initialized_span":{"raw_begin":PROGRAM_START,"raw_end_exclusive":PROGRAM_END,**hashes(original)},
      "program_payload":{**hashes(patched),"fnv1a32":f"{fnv(patched):08x}"},
      "transfer_payload":{**hashes(transfer),"fnv1a32":f"{fnv(transfer):08x}"},
      "patches":[{"raw_offset":PATCH_OFFSET,"payload_offset":PATCH_OFFSET-PROGRAM_START,"runtime_address":0x0600404c,
                  "kind":"one data-pointer literal","expected_be32":OLD_LITERAL,"replacement_be32":PRIVATE_SLOT,
                  "original_instructions_unchanged":True,"reason":"Route first unresolved ST-V service through private record-and-stop pointer; retain retail BIOS RAM"}],
      "memory_ownership":{"stage":[0x00200000,0x002724d0],"transition_page":[0x002f0000,0x002f1000],"report":[0x002f1000,0x002f1100],
                          "stack_reserved":[0x002fe000,0x002ff000],"program_destination":[0x06004000,0x060764d0],
                          "original_bss_clear":[0x060764d0,0x06100000],"retained_retail_bios":[0x06000000,0x06004000],
                          "original_vdp1_clear":[0x05c00000,0x05cc0000]},
      "trap_address":0x002f0200,"terminal_loop_address":0x002f0500,
      "expected":{"magic":0x54574233,"phase":6,"error":0,"quiesce_flags":0x3f,"validation_bits":0xf,
                  "first_service_slot":OLD_LITERAL,"original_callsite":0x0600402e,"captured_pr":0x06004032,
                  "captured_r2":PRIVATE_SLOT,"captured_r3":0x002f0200,"captured_r4":0,"captured_r5":0x05cc0000,"captured_r6":0,
                  "captured_sp":0x002feffc,"captured_sr":0xf1,"captured_sr_note":"Interrupt mask F; original final TST sets T=1",
                  "bss_nonzero_longwords":0,"vdp_nonzero_longwords":0,"bios_hashes_equal":True},
      "no_bios_binary_included":True,"runtime_execution_performed_by_payload_preparation":False}
    (HERE/"payload_manifest.json").write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps({"saved":"payload_manifest.json","program_bytes":len(patched),"program_fnv1a32":f"{fnv(patched):08x}","transfer_bytes":len(transfer)},indent=2))


if __name__=="__main__": main()
