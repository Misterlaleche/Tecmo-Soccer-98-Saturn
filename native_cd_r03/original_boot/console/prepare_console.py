"""Guarded adaptations of the original console flow and text-card timing."""
from pathlib import Path
import hashlib
import json
import struct

HERE = Path(__file__).resolve().parent
SOURCE_SHA = "01fffeb510af9b3d37ff0c702f91f12562096a091a81e8afe1cef30f5dec7f2c"
BASE = 0x06000000
START, END = 0x4000, 0xfc000
EXTRA_EXPORTS = (("console_statistics",0x6c64,0x6d1a),
                 ("console_credit_data",0x64930,0x649a4),
                 ("console_fs_error",0x649ac,0x649bc),
                 ("console_acct_tail",0x9ad4,0x9aec),
                 ("console_capa_tail",0x9af8,0x9b10),
                 ("console_table_pool",0x9b2c,0x9b48),
                 ("console_statistics_pool_b",0x6d7c,0x6d98))


def sha(data):
    return hashlib.sha256(data).hexdigest()


def patch_console(program, epr, symbols, resident, auxiliary, runtime=None, fs_exports=None, extra_exports=None, demo_loop=False):
    if len(epr) != 1048576 or sha(epr) != SOURCE_SHA:
        raise ValueError("Console patches require the verified World Cup98 source")
    if len(program) != END-START:
        raise ValueError("Console program extent differs from the initialized image")
    if len(resident) != 0x644 or resident[:4] != bytes.fromhex("000b0009"):
        raise ValueError("Console resident export must cover the credit cave and retain its RTS")
    if any(resident[0x5f8:]):
        raise ValueError("Console persistent state must start explicitly zeroed")
    if (len(auxiliary) != 0x102 or auxiliary[:2] != b"\x00\x09" or
            auxiliary[0xf2:0xfe] != bytes.fromhex("06003d3c06003d4406004a6c")):
        raise ValueError("Console auxiliary export must preserve the relocated shared literals")
    from console.audit_runtime_memory import audit_runtime_memory
    from console.audit_fs_caves import audit_fs_caves, FS_EXPORTS
    memory = audit_runtime_memory(epr)
    fs_caves = audit_fs_caves(epr)
    if fs_exports is None or set(fs_exports) != {name for name,_,_ in FS_EXPORTS}:
        raise ValueError("Console FS exports are incomplete")
    for name, lo, hi in FS_EXPORTS:
        if (len(fs_exports[name]) != hi-lo
                or symbols["_"+name+"_start"]["address"] != BASE+lo
                or symbols["_"+name+"_end"]["address"] != BASE+hi
                or not BASE+lo <= symbols["_"+name+"_used_end"]["address"] <= BASE+hi):
            raise ValueError("Console FS export exceeds its original function tail: " + name)
    if extra_exports is None or set(extra_exports) != {name for name,_,_ in EXTRA_EXPORTS}:
        raise ValueError("Console extra exports are incomplete")
    for name, lo, hi in EXTRA_EXPORTS:
        if (len(extra_exports[name]) != hi-lo
                or symbols["_"+name+"_start"]["address"] != BASE+lo
                or symbols["_"+name+"_end"]["address"] != BASE+hi
                or not BASE+lo <= symbols["_"+name+"_used_end"]["address"] <= BASE+hi):
            raise ValueError("Console extra export exceeds its audited span: " + name)
    for row in fs_caves["required_prepared_entries"]:
        at = row["raw_offset"]
        target = symbols[row["symbol"]]["address"]
        expected = bytes.fromhex(row["jump_prefix_hex"])+struct.pack(">I",target)
        if (target & 1 or not 0x06000d00 <= target < 0x06003d00
                or program[at-START:at-START+12] != expected):
            raise ValueError("Original FS entry remains active before tail reuse: " + row["symbol"])
    runtime_start, runtime_limit = memory["runtime_span"]
    if (runtime is None or not 0 < len(runtime) <= runtime_limit-runtime_start or len(runtime) & 3
            or symbols["_console_runtime_start"]["address"] != runtime_start
            or symbols["_console_runtime_binary_end"]["address"] != runtime_start+len(runtime)):
        raise ValueError("Console runtime export exceeds or mismatches its audited reservation")
    flow = json.loads((HERE / "contracts/flow.json").read_text())
    attract = json.loads((HERE / "contracts/attract.json").read_text())
    poll_region = json.loads((HERE / "contracts/poll_region.json").read_text())
    if flow["source_sha256"] != SOURCE_SHA or attract["epr_sha256"] != SOURCE_SHA:
        raise ValueError("Console research contract uses a different source")
    controls = json.loads((HERE / "contracts/control_hooks.json").read_text())
    if controls["source_epr_sha256"] != SOURCE_SHA:
        raise ValueError("Console control hooks use a different original program")

    def guards(value):
        if isinstance(value, dict):
            if "address" in value and "expected_hex" in value:
                yield value
            for child in value.values():
                yield from guards(child)
        elif isinstance(value, list):
            for child in value:
                yield from guards(child)

    for row in guards(controls):
        at = int(row["address"], 0)-BASE
        before = bytes.fromhex(row["expected_hex"])
        if (row.get("bytes", len(before)) != len(before) or not 0 <= at < at+len(before) <= len(epr)
                or epr[at:at+len(before)] != before):
            raise ValueError("Console control preimage differs at " + row["address"])
    loading = json.loads((HERE / "contracts/loading_display.json").read_text())
    if (loading["schema"] != 3 or loading["source_epr_sha256"] != SOURCE_SHA
            or loading["native_loading_enabled"] is not False):
        raise ValueError("Bootstrap-only video contract uses a different policy or original program")
    for row in loading["guards"]:
        at, before = row["raw_offset"], bytes.fromhex(row["expected_hex"])
        if (row["bytes"] != len(before) or not 0 <= at < at+len(before) <= len(epr)
                or sha(before) != row["sha256"] or epr[at:at+len(before)] != before):
            raise ValueError("Native video preimage differs: " + row["name"])
    original_video_calls = {
        0x6d78: (0x0603c7e0, [0x6c84,0x6d50]),
        0x8068: (0x0603c7e0, [0x7f96,0x802a]),
        0x82c8: (0x0603c7e0, [0x81fc]),
        0x84f0: (0x0603c7e0, [0x8400]),
        0x890c: (0x0600a19c, [0x88c0]),
    }
    video_pointers = loading["preserved_native_video_pointers"]
    if len(video_pointers) != 5 or {row["raw_offset"] for row in video_pointers} != set(original_video_calls):
        raise ValueError("Native video pointer inventory is incomplete")
    consumers = {at: [] for at in original_video_calls}
    for pc in range(0,len(epr)-1,2):
        op = struct.unpack_from(">H",epr,pc)[0]
        at = ((pc+4)&~3)+4*(op&255)
        if op >> 12 == 13 and at in consumers:
            consumers[at].append(pc)
    for row in video_pointers:
        target, uses = original_video_calls[row["raw_offset"]]
        if (row["bytes"] != 4 or row["original_target"] != target
                or row["expected_hex"] != struct.pack(">I",target).hex()
                or row["mov_l_consumers"] != uses or consumers[row["raw_offset"]] != uses):
            raise ValueError("Native video pointer is not the audited original")
    # These two now-retired coin strings have no other original consumers,
    # including pointers to their interiors. The title's third string stays.
    for begin, end, expected in ((0x060648f8,0x06064907,[0x8e78]),
                                 (0x06064908,0x0606491c,[0x8e7c])):
        actual = [at for at in range(0,len(epr)-3,2)
                  if begin <= (struct.unpack_from(">I",epr,at)[0] & 0x1fffffff) < end]
        if actual != expected:
            raise ValueError("Console join-string pointer inventory changed")
    output, patches = bytearray(program), []

    def edit(offset, before, after, kind, prepared_before=None, **evidence):
        if (len(before) != len(after) or not START <= offset < offset+len(after) <= END or
                epr[offset:offset+len(before)] != before or
                output[offset-START:offset-START+len(before)] !=
                    (before if prepared_before is None else prepared_before)):
            raise ValueError(f"Console patch preimage/extent changed: {kind} at {offset:x}")
        output[offset-START:offset-START+len(after)] = after
        patches.append(dict(kind=kind, raw_offset=offset, payload_offset=offset-START,
                            runtime_address=BASE+offset, bytes=len(after),
                            original_hex=before.hex(), replacement_hex=after.hex(),
                            original_sha256=sha(before), replacement_sha256=sha(after), **evidence))

    if demo_loop:
        from console.seq_loop import program_patches
        for row in program_patches(epr):
            edit(row["epr_offset"], bytes.fromhex(row["expected_hex"]),
                 bytes.fromhex(row["replacement_hex"]), row["kind"],
                 sequence_resource="SE_05.SEQ", original_native_bytes=10070,
                 native_bytes=10072, original_source_guard=row)
        stop_symbol = symbols.get("_twc_demo_stop_then_cleanup", {})
        veneer = bytes.fromhex("4f22d003400b00094f26d002402b000906004a0806006df2")
        if (stop_symbol.get("address") != 0x06006c64
                or extra_exports["console_statistics"][:len(veneer)] != veneer):
            raise ValueError("Demo exit veneer differs from the audited task-stack ABI")
        edit(0x6b3e, bytes.fromhex("b1580009"), bytes.fromhex("b0910009"),
             "console_demo_natural_exit_stop", original_cleanup=0x06006df2,
             stop_function=0x06004a08, veneer_address=0x06006c64,
             tailcall_preserves_original_sp_and_pr=True, original_epilogue=0x06006b42)

    cave = flow["credit_cave"]
    before = epr[0x8e88:0x94cc]
    if sha(before) != cave["sha256"]:
        raise ValueError("Original credit renderer region differs from its audited hash")
    edit(0x8e88, before, resident, "console_resident_in_former_credit_renderers",
         state_address=0x06009480, state_bytes=64, next_original_function=0x060094cc)
    before = epr[0x8a9e:0x8ba0]
    if sha(before) != poll_region["sha256"]:
        raise ValueError("Former idle-poll region differs from its audited hash")
    prepared = bytearray(before)
    # The normal service-pointer relocation has already processed these four
    # cells. Two are shared with preceding code; the other two belonged only
    # to the now-replaced poll. Preserve/retire them explicitly in the record.
    for offset in (0x8b50,0x8b54,0x8b60,0x8b6c):
        value = struct.unpack_from(">I",epr,offset)[0]
        struct.pack_into(">I",prepared,offset-0x8a9e,value+0x3700)
    edit(0x8a9e,before,auxiliary,"console_auxiliary_in_former_idle_poll",
         prepared_before=bytes(prepared),
         shared_literal_relocations=poll_region["preserved_shared_literals"],
         retired_internal_literal_cells=[0x06008b60,0x06008b6c])
    for row in poll_region["pc_relative_relocations"]:
        edit(int(row["address"],16)-BASE,bytes.fromhex(row["before"]),bytes.fromhex(row["after"]),
             "console_shared_literal_instruction_relocation")
    if len(cave["callers"]) != 19:
        raise ValueError("Incomplete credit caller inventory")
    for row in cave["callers"]:
        address = int(row["source"], 16)
        if 0x06008a9e <= address < 0x06008ba0:
            continue  # These three call sites were part of the replaced poll.
        displacement = (0x06008e88 - address - 4)//2
        if not -2048 <= displacement <= 2047:
            raise ValueError("Credit no-op branch is out of SH2 range")
        opcode = (0xb000 if row["kind"] == "BSR" else 0xa000) | (displacement & 0xfff)
        edit(address-BASE, bytes.fromhex(row["before"]), struct.pack(">H",opcode),
             "console_credit_renderer_call_to_noop", original_target=int(row["target"],16),
             replacement_target=0x06008e88, preserves_delay_slot=True)
    if (not 0x06008e8c <= symbols["_twc_console_poll"]["address"] < 0x06009480 or
            not 0x06008aa0 <= symbols["_twc_console_dispatch"]["address"] < 0x06008b90):
        raise ValueError("Console gateway must remain in the audited resident regions")
    poll = flow["idle_poll"]
    if len(poll["pointer_literals"]) != 4:
        raise ValueError("Incomplete idle-poll pointer inventory")
    for pointer in poll["pointer_literals"]:
        edit(int(pointer,16)-BASE, bytes.fromhex(poll["literal_before"]),
             struct.pack(">I", symbols["_twc_console_poll"]["address"]), "console_idle_poll_pointer")
    hook = flow["coordinator_hook"]
    edit(0x5884, bytes.fromhex(hook["before"]), bytes.fromhex(hook["replacement_prefix"])+
         struct.pack(">I",symbols["_twc_console_dispatch"]["address"]), "console_scene_dispatch")
    for name, raw, expected in (("scheduler_hook",0x4228,"060053e0"),
                                ("join_hook",0x68c8,"06008ba0")):
        hook = controls[name]
        target = symbols[hook["symbol"]]["address"]
        if (int(hook["address"],0) != BASE+raw or hook["bytes"] != 4
                or hook["expected_hex"] != expected or target & 1
                or not (0x06000d00 <= target < 0x06003d00
                        or runtime_start <= target < runtime_start+len(runtime))):
            raise ValueError("Console control hook is not the audited persistent pointer")
        edit(raw, bytes.fromhex(expected), struct.pack(">I",target),
             "console_"+name, replacement_symbol=hook["symbol"])
    for name, lo, hi in FS_EXPORTS:
        edit(lo,epr[lo:hi],fs_exports[name],"console_retired_fs_tail",
             linked_section="."+name, original_entries_verified_disabled=True,
             audit_source_sha256=fs_caves["source_epr_sha256"])
    carrier = memory["carrier_raw_span"][0]
    edit(carrier, bytes([255])*len(runtime), runtime, "console_runtime_carrier",
         runtime_destination=runtime_start, runtime_reservation=memory["runtime_span"],
         copied_by="twc_kernel_boot after PROGRAM takeover; before original BSS clear",
         source_uncached=BASE+carrier+0x20000000)
    # The removed screen is specifically the regional coin/credit statistics
    # page, not a game-options or match screen. Its delay had no START poll.
    edit(0x582a, bytes.fromhex("d387430b0009"), bytes.fromhex("000900090009"),
         "console_skip_obsolete_credit_statistics")
    from console.audit_statistics_cave import validate_statistics_install
    from console.audit_aux_caves import audit_aux_caves
    validate_statistics_install(output,epr,extra_exports["console_statistics"],
                                poll_address=symbols["_twc_console_poll"]["address"])
    auxiliary_audit = audit_aux_caves(epr,output)
    for row in auxiliary_audit["required_retired_entries"]:
        target = struct.unpack_from(">I",output,row["raw_offset"]-START+8)[0]
        if target != symbols[row["symbol"]]["address"]:
            raise ValueError("Retired original entry does not reach its linked adapter")
    for name, lo, hi in EXTRA_EXPORTS:
        edit(lo,epr[lo:hi],extra_exports[name],"console_retired_extra_span",
             linked_section="."+name,
             retirement_proof="statistics_cave" if name=="console_statistics" else "retired_aux_data")
    # Loading ends in the bootstrap. Keep every original mode/view target,
    # including the live 6d78 literal immediately before reused pool B.
    for row in video_pointers:
        at = row["raw_offset"]
        if output[at-START:at-START+4] != bytes.fromhex(row["expected_hex"]):
            raise ValueError("Native video pointer was changed by a prepared patch")
        for pc in row["mov_l_consumers"]:
            # 6c84 belonged to the statistics routine already retired above.
            if pc != 0x6c84 and output[pc-START:pc-START+6] != epr[pc:pc+6]:
                raise ValueError("Native video live caller differs from its guarded original")
    for at, original, text in ((0x648f8,b"INSERT COIN(S)\0",b"P1 Press Start"),
                               (0x64908,b"INSERT MORE COIN(S)\0",b"P2 Press Start")):
        replacement = text + bytes(len(original)-len(text))
        edit(at,original,replacement,"console_coin_prompt_to_press_start")
    pacing = json.loads((HERE / "contracts/transition_pacing.json").read_text())
    hold, guard_at = pacing["raw_offset"], pacing["guard_offset"]
    guard = bytes.fromhex(pacing["guard_hex"])
    consumers = [at for at in range(0x4000,0x764d0,2)
                 if (struct.unpack_from(">H",epr,at)[0] >> 12 == 9
                     and at+4+2*(epr[at+1]) == hold)]
    if (pacing["source_epr_sha256"] != SOURCE_SHA or hold != 0x877c
            or pacing["expected_hex"] != "00d2" or pacing["replacement_hex"] != "003c"
            or pacing["original_periods"] != 210 or pacing["new_periods"] != 60
            or consumers != [0x86c4] or consumers != pacing["literal_consumers"]
            or epr[guard_at:guard_at+len(guard)] != guard):
        raise ValueError("Console VS hold differs from its unique original consumer")
    edit(hold, bytes.fromhex(pacing["expected_hex"]), bytes.fromhex(pacing["replacement_hex"]),
         "console_vs_hold", original_periods=210, periods=60,
         purpose="Shorter fixed VS presentation; original intro, fade and A-skip polling retained")
    if len(attract["entries"]) != 112:
        raise ValueError("Incomplete text-card wait inventory")
    seen = set()
    for row in attract["entries"]:
        at, guard_at = row["epr_offset"], row["guard_offset"]
        guard = bytes.fromhex(row["guard_hex"])
        if (at in seen or epr[guard_at:guard_at+len(guard)] != guard or
                row["new_scheduler_periods"]-row["fade_in_period_budget"] != 180):
            raise ValueError("Text-card classification/guard differs from the audited script")
        seen.add(at)
        edit(at,bytes.fromhex(row["expected"]),bytes.fromhex(row["replacement"]),
             "console_attract_text_wait", scene_index=row["scene_index"],
             original_periods=row["old_scheduler_periods"],
             periods=row["new_scheduler_periods"], full_brightness_periods=180)
    crt = json.loads((HERE / "contracts/crt_runtime.json").read_text())
    if crt["input_epr_sha256"] != SOURCE_SHA or len(crt["patches"]) != 3:
        raise ValueError("CRT publication contract differs from the audited source")
    for row in crt["patches"]:
        before = bytes.fromhex(row["expected_hex"])
        if "replacement_u32_symbol" in row:
            address = symbols[row["replacement_u32_symbol"]]["address"]
            if not 0x06008e8c <= address <= 0x06009460:
                raise ValueError("CRT DMA command source is outside its persistent reservation")
            after = struct.pack(">I",address)
        else:
            after = bytearray.fromhex(row["replacement_template_hex"])
            for relocation in row["relocations"]:
                address = symbols[relocation["symbol"]]["address"]
                if not 0x06008e8c <= address < 0x06009480:
                    raise ValueError("CRT publication hook is outside its persistent reservation")
                struct.pack_into(">I",after,relocation["offset"],address)
        edit(row["epr_offset"],before,bytes(after),"console_crt_publication", purpose=row["purpose"])
    return bytes(output), patches
