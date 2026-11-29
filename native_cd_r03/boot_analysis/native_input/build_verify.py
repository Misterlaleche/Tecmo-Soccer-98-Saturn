#!/usr/bin/env python3
"""Compile native-state component for host/SH2; run host behavior contracts."""
from pathlib import Path
import hashlib
import json
import struct
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]


def run(argv):
    r = subprocess.run(argv, cwd=HERE, text=True, capture_output=True)
    if r.returncode:
        raise RuntimeError(r.stdout + r.stderr)
    return r.stdout


def main():
    build = HERE / "build"
    build.mkdir(exist_ok=True)
    run(["cc", "-std=c99", "-O2", "-Wall", "-Wextra", "-Werror",
         "twc_native_input.c", "test_native_input.c", "-o", "build/test_native_input"])
    host = json.loads(run([str(build / "test_native_input")]))
    cc = ROOT / "cd_environment/sdk/joengine-2026.7/Compiler/LINUX/bin/sh-none-elf-gcc-8.2.0"
    command = [str(cc), "-m2", "-mb", "-Os", "-ffreestanding", "-fno-builtin",
               "-fomit-frame-pointer", "-ffunction-sections", "-fdata-sections",
               "-Wall", "-Wextra", "-Werror", "-c", "twc_native_input.c",
               "-o", "build/twc_native_input.o"]
    run(command)
    data = (build / "twc_native_input.o").read_bytes()
    assert data[:7] == b"\x7fELF\x01\x02\x01"
    h = struct.unpack_from(">16sHHIIIIIHHHHHH", data)
    assert h[2] == 42
    sec = [struct.unpack_from(">10I", data, h[6] + i*h[11]) for i in range(h[12])]
    strings = sec[h[13]]
    names = data[strings[4]:strings[4]+strings[5]]
    sections = []
    undefined = []
    for s in sec:
        name = names[s[0]:].split(b"\0",1)[0].decode()
        if s[2] & 2:
            sections.append({"name":name,"bytes":s[5],"flags":s[2]})
        if s[1] == 2:
            str_sec=sec[s[6]]
            symnames=data[str_sec[4]:str_sec[4]+str_sec[5]]
            for p in range(s[4],s[4]+s[5],s[9]):
                sn,_,_,_,_,ndx=struct.unpack_from(">IIIBBH",data,p)
                if sn and ndx == 0:
                    undefined.append(symnames[sn:].split(b"\0",1)[0].decode())
    assert not undefined, undefined
    result = {"host_contract":host,
              "sh2_compile_succeeded":True,
              "sh2_text_bytes":sum(s["bytes"] for s in sections if s["flags"] & 4),
              "sh2_const_bytes":sum(s["bytes"] for s in sections if s["name"].startswith(".rodata")),
              "caller_owned_state_bytes":host["state_bytes"],
              "undefined_external_symbols":undefined,
              "object_sha256":hashlib.sha256(data).hexdigest(),
              "source_sha256":hashlib.sha256((HERE/"twc_native_input.c").read_bytes()).hexdigest(),
              "compile_command":command,
              "sections":sections,
              "actual_saturn_or_sh2_execution_performed":False,
              "scope":"Fresh two-player, shared one-coin-one-credit profile. Private accounting and explicit unsupported-state errors."}
    (HERE/"verification.json").write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps({k:v for k,v in result.items() if k not in ("sections","compile_command")},indent=2))


if __name__ == "__main__":
    main()
