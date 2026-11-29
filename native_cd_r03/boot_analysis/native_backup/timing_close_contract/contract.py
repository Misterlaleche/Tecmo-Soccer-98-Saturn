"""Read-only model of audited 688 selectors20/21, not a resident adapter.

Inputs and outputs are immutable byte snapshots. This module never accesses
emulator memory, hardware or a physical save device.
"""

U32 = 0xffffffff
BACKUP_BYTES = 552
WINDOW_BYTES = 0x300
BAD_SLOT = 0x63c1
BAD_COMMAND = 0x6881


def be32(data, offset):
    return int.from_bytes(data[offset:offset + 4], "big")


def put32(data, offset, value):
    data[offset:offset + 4] = (value & U32).to_bytes(4, "big")


def bios_add(old, delta):
    """Exact ROM0ecc..0efa arithmetic; not general unsigned saturation."""
    result = (old + delta) & U32
    return U32 if old & 0x80000000 and not result & 0x80000000 else result


def execute_source_add(cpu_rom, old, delta):
    """Execute only the seven audited opcodes reached by BIOS helper0ecc.

    This deliberately limited interpreter independently checks the model's
    signed-boundary overflow predicate against supplied BIOS instructions.
    It is not a general SH-2 emulator or an execution of the full688 routine.
    """
    pc, value, t = 0xecc, 0, False
    for _ in range(16):
        op = int.from_bytes(cpu_rom[pc:pc + 2], "big")
        if op == 0x6043:  # MOV R4,R0
            value = old & U32
        elif op == 0x4011:  # CMP/PZ R0
            t = not bool(value & 0x80000000)
        elif op & 0xff00 == 0x8b00:  # BF signed displacement
            displacement = op & 0xff
            if displacement & 0x80:
                displacement -= 0x100
            pc = pc + 4 + 2 * displacement if not t else pc + 2
            continue
        elif op == 0x305c:  # ADD R5,R0
            value = (value + delta) & U32
        elif op == 0xe0ff:  # MOV #-1,R0
            value = U32
        elif op == 0x0009:
            pass
        elif op == 0x000b:  # RTS, including the actual delay slot
            delay = int.from_bytes(cpu_rom[pc + 2:pc + 4], "big")
            if delay == 0x305c:
                value = (value + delta) & U32
            elif delay != 0x0009:
                raise ValueError(f"Unexpected return delay opcode {delay:04x}")
            return value
        else:
            raise ValueError(f"Unsupported helper opcode {op:04x} at {pc:08x}")
        pc += 2
    raise ValueError("Audited addition helper did not return within16 instructions")


def predict_close(backup, window, command, now):
    """Return predicted copies, status and delta; never mutate either input.

    Slot0/error handling is the existing native home-console policy. The
    player-duration arithmetic and successful dirty publication follow the
    supplied BIOS. Selectors00/01/10/11 are outside this closure-only model.
    """
    if len(backup) != BACKUP_BYTES or len(window) != WINDOW_BYTES:
        raise ValueError("Expected exactly552 backup bytes and0x300 window bytes")
    b, w = bytearray(backup), bytearray(window)
    error = BAD_SLOT if w[0x50] else 0
    put32(b, 548, error)
    if error:
        return bytes(b), bytes(w), -error, None
    if command not in (0x20, 0x21):
        put32(b, 548, BAD_COMMAND)
        return bytes(b), bytes(w), -BAD_COMMAND, None
    stamp = be32(w, 0x230 + 4 * (command & 1))
    delta = (now - stamp) & U32
    put32(b, 512 + 18, bios_add(be32(b, 512 + 18), delta))
    maximum = be32(b, 512 + 10)
    if maximum < delta:
        put32(b, 512 + 10, delta)
    minimum = be32(b, 512 + 14)
    if minimum == 0 or minimum > delta:
        put32(b, 512 + 14, delta)
    w[0x53] = 1
    return bytes(b), bytes(w), 0, delta
