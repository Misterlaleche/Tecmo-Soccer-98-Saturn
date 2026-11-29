#!/usr/bin/env python3
"""Read-only source audit and focused disassembly of user-supplied ST-V ROM bytes.
Writes only beneath this helper's directory. Never repairs or changes input archives.
Recovery accepts only complete local records whose size, CRC32 and SHA1 match the manifest.
"""
from pathlib import Path
import argparse, binascii, hashlib, json, struct, subprocess, zipfile, zlib

ROOT = Path(__file__).resolve().parent
INPUTS = ROOT.parent / "rom_inputs"

def hashes(b):
    return {"size_bytes":len(b), "crc32":f"{binascii.crc32(b)&0xffffffff:08x}", "sha1":hashlib.sha1(b).hexdigest(), "sha256":hashlib.sha256(b).hexdigest()}

def read_local_records(b):
    pos=0
    while pos+30<=len(b) and b[pos:pos+4]==b"PK\x03\x04":
        _,version,flags,method,mtime,mdate,crc,csize,usize,nlen,xlen=struct.unpack_from("<IHHHHHIIIHH",b,pos)
        name=b[pos+30:pos+30+nlen].decode("utf-8")
        start=pos+30+nlen+xlen
        end=start+csize
        item={"filename":name,"header_offset":pos,"flags":flags,"method":method,"compressed_size":csize,"declared_size":usize,"declared_crc32":f"{crc:08x}","payload_start":start,"payload_end_exclusive":end}
        if flags&9:
            item["status"]="unsupported_encryption_or_data_descriptor"
            yield item,None
            break
        if end>len(b):
            item.update(status="truncated_compressed_payload",available_compressed_bytes=max(0,len(b)-start),missing_compressed_bytes=end-len(b))
            yield item,None
            break
        payload=b[start:end]
        data=zlib.decompress(payload,-15) if method==8 else payload if method==0 else None
        item["status"]="complete_local_record" if data is not None else "unsupported_compression"
        yield item,data
        pos=end

def audit(inputs=INPUTS):
    manifest=json.loads((ROOT/"manifest.json").read_text())
    expected={r["filename"]:r for r in manifest["roms"]}
    path=Path(inputs)/"twcup98.zip"
    b=path.read_bytes()
    result={"schema_version":1,"source_archive":str(path),"source_archive_hashes":hashes(b),"zip_central_directory_present":b.rfind(b"PK\x01\x02")>=0,"zip_eocd_present":b.rfind(b"PK\x05\x06")>=0,"input_unchanged":True,"roms":[]}
    (ROOT/"recovered").mkdir(exist_ok=True)
    for record,data in read_local_records(b):
        ex=expected.get(record["filename"])
        record["expected"]={k:ex[k] for k in ("size_bytes","crc32","sha1")} if ex else None
        if data is not None:
            actual=hashes(data)
            record["actual"]=actual
            record["matches_manifest"]=bool(ex and all(actual[k]==ex[k] for k in ("size_bytes","crc32","sha1")))
            record["matches_local_zip_record"]=actual["size_bytes"]==record["declared_size"] and actual["crc32"]==record["declared_crc32"]
            if record["matches_manifest"] and record["matches_local_zip_record"]:
                dst=ROOT/"recovered"/record["filename"]
                dst.write_bytes(data)
                record["recovered_path"]=str(dst)
        else:
            record["matches_manifest"]=None
        result["roms"].append(record)
    result["all_five_roms_verified"]=len(result["roms"])==5 and all(x.get("matches_manifest") is True for x in result["roms"])
    result["verified_rom_count"]=sum(x.get("matches_manifest") is True for x in result["roms"])
    result["verified_rom_bytes"]=sum(x["actual"]["size_bytes"] for x in result["roms"] if x.get("matches_manifest") is True)
    result["bios_archive"]={"path":str(Path(inputs)/"stvbios.zip"),"hashes":hashes((Path(inputs)/"stvbios.zip").read_bytes()),"roms":[]}
    with zipfile.ZipFile(Path(inputs)/"stvbios.zip") as z:
        for info in z.infolist():
            data=z.read(info.filename)
            result["bios_archive"]["roms"].append({"filename":info.filename,**hashes(data)})
            if info.filename=="epr-17952a.ic8":
                (ROOT/"recovered"/info.filename).write_bytes(data)
    p=ROOT/"actual_rom_audit.json"
    p.write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps({"audit_path":str(p),"verified_rom_count":result["verified_rom_count"],"verified_rom_bytes":result["verified_rom_bytes"],"all_five_roms_verified":result["all_five_roms_verified"],"rom_status":[{k:x.get(k) for k in ["filename","status","matches_manifest","missing_compressed_bytes"]} for x in result["roms"]]},indent=2))
    return result

def disassemble(data,lo,hi,base=0):
    words=[(o,int.from_bytes(data[o:o+2],"big")) for o in range(lo,min(hi,len(data)-1),2)]
    inp="".join(f"{(base+o)&0xffffffff:08x} {v:04x}\n" for o,v in words)
    proc=subprocess.run([str(ROOT/"dasm/sh2_dasm")],input=inp,text=True,capture_output=True,check=True)
    rows=[]
    for (off,op),asm in zip(words,proc.stdout.splitlines()):
        pc=(base+off)&0xffffffff
        row={"file_offset":off,"pc":pc,"opcode":f"{op:04x}","assembly":asm}
        if op>>12 in (9,13):
            sz=2 if op>>12==9 else 4
            a=pc+4+(op&255)*2 if sz==2 else ((pc+4)&~3)+(op&255)*4
            raw=a-base
            row["literal_address"]=a
            row["literal_file_offset"]=raw
            row["literal_size"]=sz
            if 0<=raw<=len(data)-sz:row["literal_value"]=int.from_bytes(data[raw:raw+sz],"big")
        rows.append(row)
    return rows

def main():
    ap=argparse.ArgumentParser()
    sub=ap.add_subparsers(dest="command",required=True)
    a=sub.add_parser("audit")
    a.add_argument("--inputs",type=Path,default=INPUTS,help="Directory containing twcup98.zip and stvbios.zip; originals remain unchanged.")
    d=sub.add_parser("disasm")
    d.add_argument("file")
    d.add_argument("start",type=lambda x:int(x,0))
    d.add_argument("end",type=lambda x:int(x,0))
    d.add_argument("--base",type=lambda x:int(x,0),default=0,help="PC = file offset + base; this is a supplied hypothesis, not inferred relocation.")
    d.add_argument("--json",action="store_true")
    args=ap.parse_args()
    if args.command=="audit":audit(args.inputs);return
    rows=disassemble(Path(args.file).read_bytes(),args.start,args.end,args.base)
    if args.json: print(json.dumps(rows,indent=2));return
    for r in rows:
        ann=""
        if "literal_value" in r:ann=f" ; [{r['literal_address']:08x}] = {r['literal_value']:0{r['literal_size']*2}x}"
        print(f"{r['file_offset']:06x} | {r['pc']:08x}: {r['opcode']}  {r['assembly']}{ann}")

if __name__=="__main__":main()

