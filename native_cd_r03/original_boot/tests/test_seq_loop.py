"""Behavioral checks against original World Cup SEQ bytes, not fixture copies.

The small test decoder follows SG_DRV 1.30's observed event subset, separately
from the transformer's validation. It expands references and applies loop
markers, but never produces audio or emulates the Saturn.
"""
import hashlib
import importlib.util
from pathlib import Path
import struct
import unittest

BOOT = Path(__file__).resolve().parents[1]
ASSET = BOOT.parent / 'assets/filesystem/SE_05.SEQ'
ORIGINAL_SHA = '6c77375ae13bec5ba5759e88b36b7ba6b8f6ca23eccb875f9beddc0df28f067b'
DRIVER_SHA = '5e7f7b6b2275afaffe351267fbd382a949b12250a6feabfb36f53b030b2d3000'


def driver_tempo(data, updates=100000):
    """Model the real driver's unsigned tempo countdown, one 2ms poll at a time.

    SG_DRV 44f8..4532 initializes the tempo, 4778..47e8 subtracts the
    fixed-point advance and branches on unsigned borrow, and 50d8..510a
    consumes tempo entries. The event cursor does not reset this state.
    This is independent of the production validator and generates no audio.
    """
    song = struct.unpack_from('>I', data, 6)[0]
    resolution, _, event_offset, loop_offset = struct.unpack_from('>4H', data, song)
    end = song+event_offset
    pointer = song+8
    delta, tempo = struct.unpack_from('>II', data, pointer)
    pointer += 8
    countdown = delta << 8
    advance = 0x7d000 // (tempo // resolution)
    transitions = [(0, delta, tempo, advance, countdown)]
    boundaries, ticks = [], 0
    for poll in range(1, updates+1):
        # SUB.L D0,$1c(A6) sets C on borrow; BCC skips the fetch unless C=1.
        borrow = countdown < advance
        countdown = (countdown-advance) & 0xffffffff
        if borrow:
            if pointer == end:
                if not loop_offset:
                    break
                pointer = song+loop_offset
            delta, tempo = struct.unpack_from('>II', data, pointer)
            pointer += 8
            countdown = (countdown+(delta << 8)) & 0xffffffff
            advance = 0x7d000 // (tempo // resolution)
            transitions.append((poll, delta, tempo, advance, countdown))
        # The event scheduler at4896 executes after the tempo update.
        ticks += advance
        if ticks >= (len(boundaries)+1)*6840*256:
            boundaries.append(dict(poll=poll, tempo=tempo, advance=advance))
    return dict(transitions=transitions, boundaries=boundaries, next_tempo=pointer,
                tempo=tempo, advance=advance, countdown=countdown)


def driver_events(data, repeat_count=0):
    """Return musical events and loop-boundary ticks under the actual decoder.

    SG_DRV 4d36 reads delta before returning a musical event, 4fb8 expands
    reference81, 4fd4 saves the first loop target then branches on later82,
    4ff6 returns end. Only event types present in this source are accepted.
    """
    song = struct.unpack_from('>I', data, 6)[0]
    start = song + struct.unpack_from('>H', data, song+4)[0]
    pc, ticks, loop, remaining, saved = start, 0, None, 0, None
    events, boundaries = [], []
    for _ in range(30000):
        if not start <= pc < len(data):
            raise ValueError('event read exceeds the bank')
        op = data[pc]; pc += 1
        if op == 0x83:
            return events, boundaries
        if op == 0x82:
            ticks += data[pc]; pc += 1
            if loop is None:
                loop = pc
            else:
                boundaries.append(ticks)
                if len(boundaries) >= repeat_count:
                    return events, boundaries
                pc = loop
            continue
        if op == 0x81:
            if remaining:
                raise ValueError('nested reference')
            target, remaining = struct.unpack_from('>HB', data, pc)
            pc += 3; saved = pc; pc = start+target
            continue
        if op < 0x80:
            key, velocity, gate, delta = data[pc:pc+4]; pc += 4
            ticks += delta + (0x100 if op & 0x20 else 0)
            events.append((ticks, 0x90 | (op & 0x0f), key, velocity,
                           gate + (0x100 if op & 0x40 else 0)))
        elif 0xb0 <= op <= 0xbf:
            controller, value, delta = data[pc:pc+3]; pc += 3
            ticks += delta
            events.append((ticks, op, controller, value))
        elif 0xc0 <= op <= 0xcf or 0xe0 <= op <= 0xef:
            value, delta = data[pc:pc+2]; pc += 2
            ticks += delta
            events.append((ticks, op, value))
        else:
            raise ValueError(f'unexpected event {op:02x}')
        if remaining:
            remaining -= 1
            if not remaining:
                pc = saved
    raise ValueError('unterminated sequence')


class DemoSequenceLoop(unittest.TestCase):
    def source(self):
        self.assertTrue(ASSET.is_file(), 'verified local World Cup source SE_05.SEQ is required')
        data = ASSET.read_bytes()
        self.assertEqual(hashlib.sha256(data).hexdigest(), ORIGINAL_SHA)
        return data

    def module(self):
        path = BOOT / 'console/seq_loop.py'
        self.assertTrue(path.is_file(), 'native demo sequence transform is not implemented')
        spec = importlib.util.spec_from_file_location('seq_loop_under_test', path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    def transform(self, data):
        return self.module().transform_demo_seq(data)

    def verified_driver(self):
        driver = (ASSET.parent / 'SG_DRV.DAT').read_bytes()
        self.assertEqual(hashlib.sha256(driver).hexdigest(), DRIVER_SHA)
        guards = {
            0x4514: 'e1892d41001c',  # initialize, not add, the first countdown
            0x4778: '202e001491ae001c6400006a',  # unsigned BCC, not BPL
            0x47c2: '2d41000c2d420008e189d3ae001c',
            0x47d0: '302e000684c0203c0007d00080c202800000ffff2d4000142d400030',
            0x4fd4: '7e001e18d2870ca90000000000046700000a206900046000fd4a234800046000fd42',
            0x50c2: '3e28000667000008de8823470014',  # song-relative loop offset
            0x50d8: '700024690010b5e9000c6600001e0ca900000000001466000008'
                    '70016000fda223690014001024690010221a2c1a234a00106000fd8c',
        }
        for offset, expected in guards.items():
            self.assertEqual(driver[offset:offset+len(bytes.fromhex(expected))].hex(), expected)
        return driver

    def test_repeats_all_original_events_after_final_notes_finish(self):
        # Catches: missing/incorrect loop start, stale reference offsets, early
        # repeat that truncates the final sustained notes, dropped music events.
        original = self.source()
        reference, original_boundaries = driver_events(original)
        self.assertEqual(original_boundaries, [])
        self.assertEqual(len(reference), 3389)
        self.assertEqual(reference[-1][0], 6648)
        self.assertEqual(max(e[0]+e[4] for e in reference if e[1]>>4 == 9), 6840)
        derived, report = self.transform(original)
        repeated, boundaries = driver_events(derived, repeat_count=2)
        self.assertEqual(boundaries, [6840, 13680])
        self.assertEqual(repeated[:len(reference)], reference)
        self.assertEqual(repeated[len(reference):], [(e[0]+6840, *e[1:]) for e in reference])
        self.assertEqual(report['loop_period_ticks'], 6840)

    def test_preserves_song_zero_except_explicit_demo_tempo_loop_header(self):
        # The sole permitted header edit skips the zero-duration initial tempo
        # when repeating; all song0, bank pointers and tempo entries stay exact.
        original = self.source()
        derived, report = self.transform(original)
        self.assertEqual(len(derived), 10072)
        expected_header = bytearray(original[:0x50])
        expected_header[0x3e:0x40] = bytes.fromhex('0010')
        self.assertEqual(derived[:0x50], expected_header)
        self.assertEqual(report['schema'], 'twc98-demo-sequence-loop-v2')
        self.assertEqual(derived[0x50:0x52], b'\x82\x00')
        self.assertEqual(derived[-2:], b'\x82\xc0')
        self.assertEqual(ASSET.read_bytes(), original)

    def test_real_driver_zero_delta_loop_underflows_instead_of_advancing(self):
        # This regression model must reproduce Y/Z, including the unsigned
        # carry branch. Treating the countdown as signed would hide the fault.
        self.verified_driver()
        state = driver_tempo(self.source())
        self.assertEqual([(x[1],x[2],x[3]) for x in state['transitions']],
                         [(0,500000,49), (6840,410958,59), (0,500000,49)])
        self.assertGreaterEqual(len(state['boundaries']), 2)
        self.assertEqual(state['tempo'], 500000)
        self.assertEqual(state['advance'], 49)
        self.assertGreater(state['countdown'], 0xff000000)
        self.assertEqual(state['next_tempo'], 0x48)

    def test_derived_tempo_repeats_the_first_pass_rate_without_unsigned_underflow(self):
        self.verified_driver()
        original = self.source()
        derived, report = self.transform(original)
        before, after = driver_tempo(original), driver_tempo(derived)
        # Initialization and the first native-rate passage are bit-for-bit the
        # same model state. Subsequent passages must retain that rate.
        self.assertEqual(after['transitions'][:2], before['transitions'][:2])
        self.assertGreaterEqual(len(after['transitions']), 4)
        self.assertTrue(all(x[1:4] == (6840,410958,59) for x in after['transitions'][1:]))
        self.assertTrue(all(x['tempo'] == 410958 and x['advance'] == 59
                            for x in after['boundaries']))
        periods = [after['boundaries'][0]['poll']] + [b['poll']-a['poll']
                    for a,b in zip(after['boundaries'],after['boundaries'][1:])]
        self.assertLessEqual(max(periods)-min(periods), 1)
        self.assertLess(after['countdown'], 6840*256)
        self.assertEqual(report['tempo_loop']['duration_ticks'], 6840)
        self.assertEqual(report['tempo_loop']['microseconds_per_quarter'], 410958)
        self.assertEqual(report['tempo_loop']['driver_tick_advance_q8'], 59)

    def test_validation_rejects_legacy_tempo_loop_and_unrelated_header_changes(self):
        original = self.source()
        derived, _ = self.transform(original)
        changed = bytearray(derived); changed[0x3e:0x40] = bytes.fromhex('0008')
        with self.assertRaisesRegex(ValueError, 'tempo'):
            self.module().validate_demo_seq(original, changed)
        for offset in (0x00,0x38,0x3a,0x3c,0x40,0x44,0x48,0x4c):
            with self.subTest(offset=offset):
                changed = bytearray(derived); changed[offset] ^= 1
                with self.assertRaises(ValueError):
                    self.module().validate_demo_seq(original, changed)

    def test_repeated_notes_restore_written_controller_and_program_values(self):
        # Loop82 does not reset channel state. Verify the original stream
        # re-establishes every state value it writes before that channel's notes.
        # This deliberately does not claim identical envelopes or audible PCM.
        original = self.source()
        derived, _ = self.transform(original)
        source, _ = driver_events(original)
        repeated, _ = driver_events(derived, repeat_count=2)
        def note_states(events):
            controls, notes = {}, []
            for tick, op, *args in events:
                channel = op & 15
                state = controls.setdefault(channel,{})
                if op >> 4 == 9:
                    notes.append((op, tuple(args), tuple(sorted(state.items()))))
                elif op >> 4 == 11:
                    state[('cc',args[0])] = args[1]
                else:
                    state[('program' if op >> 4 == 12 else 'pitch',0)] = args[0]
            return notes
        notes = note_states(source)
        self.assertEqual(len(notes),2450)
        self.assertEqual(note_states(repeated),notes+notes)

    def test_guards_the_complete_verified_source_and_rejects_double_transform(self):
        # Catches silent acceptance of another game/version or a modified tail.
        original = self.source()
        changed = bytearray(original); changed[-1] ^= 1
        with self.assertRaisesRegex(ValueError, 'SHA256'):
            self.transform(changed)
        derived, _ = self.transform(original)
        with self.assertRaisesRegex(ValueError, 'SHA256'):
            self.transform(derived)

    def test_native_load_and_sound_map_cover_the_new_terminal_marker(self):
        # Catches retaining original10070-byte native length while moving the
        # final marker beyond it; the physical ISO file size alone is insufficient.
        original = self.source()
        derived, report = self.transform(original)
        epr = (BOOT.parents[1] / 'intake_r02/recovered/epr20819.24').read_bytes()
        patched = bytearray(epr)
        patches = report['program_patches']
        self.assertEqual({p['epr_offset'] for p in patches}, {0x99dc, 0x65197})
        for p in patches:
            at = p['epr_offset']; before = bytes.fromhex(p['expected_hex'])
            after = bytes.fromhex(p['replacement_hex'])
            self.assertEqual(epr[at:at+len(before)], before)
            patched[at:at+len(after)] = after
        native_size = struct.unpack_from('>H', patched, 0x99dc)[0]
        map_size = struct.unpack_from('>I', patched, 0x65195)[0]
        map_start = struct.unpack_from('>I', patched, 0x65191)[0] & 0xffffff
        self.assertEqual(native_size, len(derived))
        self.assertEqual(map_size, len(derived))
        self.assertEqual(map_start, 0x6c656)
        self.assertEqual(derived[native_size-2:native_size], b'\x82\xc0')
        self.assertLessEqual(map_start+map_size, 0x80000)

    def test_validation_rejects_a_repeat_before_final_notes_finish(self):
        # Catches an accidental82 00 loop-end after the transform.
        original = self.source()
        derived, _ = self.transform(original)
        changed = bytearray(derived); changed[-1] = 0
        with self.assertRaises(ValueError):
            self.module().validate_demo_seq(original, changed)

    def test_validation_rejects_a_reference_into_the_wrong_event(self):
        # A syntactically plausible but stale81 target must not pass preservation.
        original = self.source()
        derived, report = self.transform(original)
        changed = bytearray(derived)
        at = report['references'][0]['derived_opcode_offset']+1
        old = struct.unpack_from('>H', changed, at)[0]
        struct.pack_into('>H', changed, at, old-2)
        with self.assertRaises(ValueError):
            self.module().validate_demo_seq(original, changed)

    def test_program_patch_contract_requires_the_verified_epr(self):
        # Catches supplying an unchecked program/map variant to the build.
        epr = (BOOT.parents[1] / 'intake_r02/recovered/epr20819.24').read_bytes()
        method = getattr(self.module(), 'program_patches', None)
        self.assertTrue(callable(method), 'guarded PROGRAM patch API is not implemented')
        patches = method(epr)
        _, report = self.transform(self.source())
        self.assertEqual(patches, report['program_patches'])
        changed = bytearray(epr); changed[0x65197] ^= 1
        with self.assertRaisesRegex(ValueError, 'SHA256'):
            method(changed)


if __name__ == '__main__':
    unittest.main()
