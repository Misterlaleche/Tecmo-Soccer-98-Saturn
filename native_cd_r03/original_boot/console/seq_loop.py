"""Derive a looping copy of World Cup's demo song for the console build.

The original asset is never changed. This transform is restricted by its full
SHA256 and the original SG_DRV.DAT Ver1.30 decoder semantics:

* 68K 0x5098..0x50a8 clears the event-loop pointer when a song starts.
* 0x4fd4..0x4ff2: the first82 stores the following event address; subsequent82
  add their delta then resume there. One82 at EOF alone is not a valid loop.
* 0x4fb8..0x4fd0:81 targets are relative to the event stream start.
* 0x50b0..0x5106 handles the independent tempo-loop offset (song header+6).
* 0x4778..0x47cc subtracts from an unsigned32-bit tempo countdown, fetching
  only on borrow. Repeating a zero-duration tempo leaves it underflowed.

Insert82 00 at the event start and use82 c0 at the end. The192 ticks preserve
the final sustained notes through tick6840. Rebase every81 target by2. The
three original bytes after83 supply space, so physical file size stays fixed.
Change only song1's tempo-loop offset from8 to16: the loop then starts at
the original positive-duration entry (6840 ticks,410958us/quarter), skipping
the zero-duration initialization entry. All tempo values, song0 and other
header bytes remain exact; both native10070-byte extent fields MUST become10072.

This module does not modify PROGRAM.BIN, patch a running machine, build a disc
or provide evidence of audible continuity. The build must apply the two
guarded PROGRAM patches returned in the report and validate playback separately.
"""
import hashlib
import struct

SOURCE_SHA256 = '6c77375ae13bec5ba5759e88b36b7ba6b8f6ca23eccb875f9beddc0df28f067b'
DRIVER_SHA256 = '5e7f7b6b2275afaffe351267fbd382a949b12250a6feabfb36f53b030b2d3000'
EPR_SHA256 = '01fffeb510af9b3d37ff0c702f91f12562096a091a81e8afe1cef30f5dec7f2c'
EVENT_START = 0x50
ORIGINAL_END = 0x2754
BANK_BYTES = 0x2758
NATIVE_ORIGINAL_BYTES = 0x2756
LOOP_PERIOD = 6840
LOOP_TAIL = 192
TEMPO_LOOP_FIELD = 0x3e
TEMPO_LOOP_OFFSET = 16


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _source(data):
    data = bytes(data)
    _require(_sha(data) == SOURCE_SHA256, 'SE_05.SEQ source SHA256 differs from verified World Cup asset')
    return data


def _program_patch_specs():
    return [
        dict(kind='demo_sequence_native_read_length', epr_offset=0x99dc,
             program_offset=0x59dc, expected_hex='2756', replacement_hex='2758',
             consumer_address='06009942', consumer_preimage_hex='9e4b'),
        dict(kind='demo_sequence_sound_map_length', epr_offset=0x65197,
             program_offset=0x61197, expected_hex='2756', replacement_hex='2758',
             guard_offset=0x65189, guard_hex='0000b000000616561006c65600002756ffff')]


def program_patches(epr):
    """Return the two native extent edits only for the verified original EPR."""
    epr = bytes(epr)
    _require(_sha(epr) == EPR_SHA256, 'source EPR SHA256 differs from verified World Cup chip')
    patches = _program_patch_specs()
    for patch in patches:
        off = patch['epr_offset']
        before = bytes.fromhex(patch['expected_hex'])
        _require(epr[off:off+len(before)] == before, 'native extent preimage differs')
        if 'guard_offset' in patch:
            guard = bytes.fromhex(patch['guard_hex'])
            off = patch['guard_offset']
            _require(epr[off:off+len(guard)] == guard, 'sound map guard differs')
        if 'consumer_address' in patch:
            off = int(patch['consumer_address'], 16)-0x06000000
            before = bytes.fromhex(patch['consumer_preimage_hex'])
            _require(epr[off:off+len(before)] == before, 'native load consumer differs')
    return patches


def _event(data, offset):
    """Read only the event forms present in the guarded original song."""
    _require(EVENT_START <= offset < len(data), 'sequence event outside bank')
    op = data[offset]
    if op < 0x80:
        width = 5
    elif op == 0x81 or 0xb0 <= op <= 0xbf:
        width = 4
    elif op in (0x82,):
        width = 2
    elif op == 0x83:
        width = 1
    elif 0xc0 <= op <= 0xcf or 0xe0 <= op <= 0xef:
        width = 3
    else:
        raise ValueError(f'unsupported sequence event {op:02x} at{offset:x}')
    _require(offset+width <= len(data), 'truncated sequence event')
    return data[offset:offset+width]


def _physical_references(data):
    """Locate references using event boundaries, never a raw byte search."""
    pos, references = EVENT_START, []
    while pos <= ORIGINAL_END:
        event = _event(data, pos)
        if event[0] == 0x83:
            _require(pos == ORIGINAL_END, 'unexpected original end position')
            return references
        if event[0] == 0x81:
            target = int.from_bytes(event[1:3], 'big')
            _require(EVENT_START+target < ORIGINAL_END, 'reference target outside music')
            references.append((pos, target, event[3]))
        pos += len(event)
    raise ValueError('original sequence has no end event')


def _decode(data, loops=0):
    """Expand references and loop control without generating sound.

    Returns original encoded musical events with their absolute tick, plus
    loop-boundary ticks and latest note gate end. Scope is the exact song's
    event set. A nested reference or malformed stream fails closed.
    """
    pos = EVENT_START
    ticks = latest_note_end = 0
    loop_start = reference_return = None
    reference_count = 0
    events, boundaries = [], []
    for _ in range(30000):
        event = _event(data, pos)
        pos += len(event)
        op = event[0]
        if op == 0x83:
            _require(not reference_count, 'end event inside reference')
            return events, boundaries, latest_note_end
        if op == 0x81:
            _require(not reference_count and event[3], 'invalid or nested reference')
            reference_return = pos
            reference_count = event[3]
            pos = EVENT_START+int.from_bytes(event[1:3], 'big')
            continue
        if op == 0x82:
            _require(not reference_count, 'loop marker inside reference')
            ticks += event[1]
            if loop_start is None:
                loop_start = pos
            else:
                boundaries.append(ticks)
                if loops and len(boundaries) >= loops:
                    return events, boundaries, latest_note_end
                pos = loop_start
            continue
        ticks += event[-1] + (256 if op < 0x80 and op & 0x20 else 0)
        events.append((ticks, event[:-1]))
        if op < 0x80:
            gate = event[3] + (256 if op & 0x40 else 0)
            latest_note_end = max(latest_note_end, ticks+gate)
        if reference_count:
            reference_count -= 1
            if not reference_count:
                pos = reference_return
    raise ValueError('sequence does not reach the required boundary')


def validate_demo_seq(original, derived):
    """Reject a derived bank unless two periods preserve the complete score."""
    original = _source(original)
    derived = bytes(derived)
    _require(len(derived) == BANK_BYTES, 'derived sequence bank size changed')
    _require(derived[:TEMPO_LOOP_FIELD] == original[:TEMPO_LOOP_FIELD] and
             derived[TEMPO_LOOP_FIELD+2:EVENT_START] == original[TEMPO_LOOP_FIELD+2:EVENT_START],
             'song0, pointers or unrelated tempo/header changed')
    _require(struct.unpack_from('>H', derived, TEMPO_LOOP_FIELD)[0] == TEMPO_LOOP_OFFSET,
             'tempo loop must skip the zero-duration initialization entry')
    _require(derived[EVENT_START:EVENT_START+2] == b'\x82\x00', 'missing initial loop marker')
    _require(derived[-2:] == b'\x82\xc0', 'loop must preserve the final192 note ticks')
    score, original_loops, last_note = _decode(original)
    _require(not original_loops and len(score) == 3389, 'original score structure differs')
    _require(score[-1][0] == 6648 and last_note == LOOP_PERIOD, 'original note tail differs')
    actual, boundaries, _ = _decode(derived, loops=2)
    expected = score+[(tick+LOOP_PERIOD, event) for tick, event in score]
    _require(boundaries == [LOOP_PERIOD, 2*LOOP_PERIOD], 'loop period differs from original score duration')
    _require(actual == expected, 'derived music events or their timing differ')
    # The first tempo entry is consumed only during initialization. At a
    # later rollover, SUB.L has already underflowed the uint32 countdown;
    # adding a zero duration would leave it near2**32 and freeze the wrong
    # tempo (500000 instead of410958). Loop directly to the positive entry.
    _require(struct.unpack_from('>HH', original, 0x3c) == (24, 8), 'tempo/event pointers differ')
    _require(struct.unpack_from('>4I', original, 0x40) == (0, 500000, LOOP_PERIOD, 410958),
             'original tempo loop differs')
    song = struct.unpack_from('>I', derived, 6)[0]
    resolution = struct.unpack_from('>H', derived, song)[0]
    loop_entry = song+TEMPO_LOOP_OFFSET
    duration, tempo = struct.unpack_from('>II', derived, loop_entry)
    _require(song == 0x38 and resolution == 48 and loop_entry == 0x48 and
             loop_entry+8 == EVENT_START and duration == LOOP_PERIOD and tempo == 410958,
             'tempo loop entry or positive countdown duration differs')
    return dict(musical_event_count_per_period=len(score), loop_period_ticks=LOOP_PERIOD,
                original_last_event_tick=6648, original_last_note_end_tick=last_note,
                loop_tail_ticks=LOOP_TAIL, validated_periods=2,
                all_original_musical_events_preserved=True, tempo_table_bytes_unchanged=True,
                tempo_loop=dict(header_field_offset=TEMPO_LOOP_FIELD,
                    original_hex='0008', derived_hex='0010', song_offset=song,
                    original_entry_offset=song+8, derived_entry_offset=loop_entry,
                    initial_duration_ticks=0, initial_microseconds_per_quarter=500000,
                    duration_ticks=duration, microseconds_per_quarter=tempo,
                    driver_tick_advance_q8=0x7d000//(tempo//resolution),
                    first_pass_initialization_unchanged=True,
                    zero_duration_countdown_underflow_avoided=True,
                    countdown_semantics='uint32 SUB.L; fetch on unsigned borrow; add duration<<8'))


def transform_demo_seq(source):
    """Return (derived_bytes, audit_report), with no filesystem side effects."""
    original = _source(source)
    _require(original[ORIGINAL_END:] == b'\x83\x00\x00\x01', 'original post-end bytes differ')
    music = bytearray(original[EVENT_START:ORIGINAL_END])
    references = []
    for offset, target, count in _physical_references(original):
        _require(target+2 <= 0xffff, 'reference rebase exceeds16 bits')
        struct.pack_into('>H', music, offset-EVENT_START+1, target+2)
        references.append(dict(original_opcode_offset=offset, derived_opcode_offset=offset+2,
                               original_target=target, derived_target=target+2, event_count=count))
    _require(len(references) == 199, 'original reference count differs')
    header = bytearray(original[:EVENT_START])
    struct.pack_into('>H', header, TEMPO_LOOP_FIELD, TEMPO_LOOP_OFFSET)
    derived = bytes(header)+b'\x82\x00'+bytes(music)+b'\x82\xc0'
    semantics = validate_demo_seq(original, derived)
    report = dict(schema='twc98-demo-sequence-loop-v2', source_sha256=SOURCE_SHA256,
                  derived_sha256=_sha(derived), required_driver_sha256=DRIVER_SHA256,
                  original_epr_sha256=EPR_SHA256, physical_bytes=len(derived),
                  original_native_bytes=NATIVE_ORIGINAL_BYTES, derived_native_bytes=len(derived),
                  initial_marker_offset=EVENT_START, final_marker_offset=len(derived)-2,
                  initial_marker_hex='8200', final_marker_hex='82c0',
                  reference_count=len(references), references=references,
                  program_patches=_program_patch_specs(),
                  sound_ram_start=0x6c656, sound_ram_end_exclusive=0x6edae,
                  native_extent_patches_required=True, source_modified=False,
                  explicit_stop_on_natural_scene3_exit_required=True,
                  evidence=dict(driver_version='Ver1.30 95/04/26',
                      loop_handler_68k='4fd4..4ff2', reference_handler_68k='4fb8..4fd0',
                      event_initialization_68k='5098..50ac', tempo_loop_68k='50b0..510a',
                      tempo_countdown_68k='4778..47e8', tempo_initialization_68k='44d4..4532',
                      original_end_handling_68k='48ea..490a,497e..498e',
                      primary_documents=[
                          'https://antime.kapsi.fi/sega/files/ST-241-042795.pdf',
                          'https://antime.kapsi.fi/sega/files/ST-166-R4-012395.pdf',
                          'https://www.infochunk.com/saturn/segahtml_en/sndt/prog/drve/sndmidi.htm'],
                      independent_format_implementation=[
                          'https://github.com/mistydemeo/seq2mid/blob/master/seqformat.txt',
                          'https://github.com/mistydemeo/seq2mid/blob/master/decode0.c']),
                  audible_continuity_verified=False, **semantics)
    return derived, report
