#!/usr/bin/env python3
"""Measure the PCM tail of an already independently audited return capture."""
import argparse
from array import array
import hashlib
import json
import math
from pathlib import Path
import runpy
import sys
import wave

sys.dont_write_bytecode = True
p = argparse.ArgumentParser(description=__doc__)
p.add_argument("--audit", type=Path, required=True)
p.add_argument("--repo", type=Path, required=True)
p.add_argument("--output", type=Path, required=True)
a = p.parse_args()
d = json.loads(a.audit.read_text())
assert d["verified"] is True, "Existing independent audit must pass"
wav = Path(d["media"]["wav"]["path"])
before = hashlib.sha256(wav.read_bytes()).hexdigest()
assert before == d["media"]["wav"]["sha256"]
with wave.open(str(wav), "rb") as f:
    channels, width, rate, frames, compression, _ = f.getparams()
    assert (channels, width, rate, compression) == (2, 2, 44100, "NONE")
    pcm = f.readframes(frames)
assert len(pcm) == frames * 4
assert hashlib.sha256(pcm).hexdigest() == d["media"]["wav"]["pcm_sha256"]
v = array("h")
v.frombytes(pcm)
if sys.byteorder != "little":
    v.byteswap()
seconds = []
for start in range(0, frames, rate):
    end = min(frames, start + rate)
    values = [v[start * 2 + ch:end * 2:2] for ch in range(2)]
    seconds.append(dict(start_seconds=start / rate, end_seconds=end / rate,
        samples_per_channel=end - start,
        rms_by_channel=[math.sqrt(sum(x * x for x in c) / len(c)) for c in values],
        nonzero_samples_by_channel=[sum(x != 0 for x in c) for c in values]))
last = next((i for i in range(len(v) - 1, -1, -1) if v[i] != 0), None)
tail_start = 0 if last is None else last // 2 + 1
state = Path(d["snapshots"]["after"]["path"])
assert hashlib.sha256(state.read_bytes()).hexdigest() == d["snapshots"]["after"]["sha256"]
reader = runpy.run_path(str(a.repo / "cd_environment/read_state_memory.py"))
_, _, fields, _ = reader["load_state"](state)
_, high = reader["memory_bytes"](fields, "WorkRAMH")
endpoint = dict(scene=high[0x792a5], match_active=high[0x792af],
    console_screen=high[0x948e], selected_players=int.from_bytes(high[0x97148:0x9714a], "big"))
assert hashlib.sha256(wav.read_bytes()).hexdigest() == before
result = dict(run=d["run"], source_audit_sha256=hashlib.sha256(a.audit.read_bytes()).hexdigest(),
    wav_sha256=before, pcm_sha256=hashlib.sha256(pcm).hexdigest(), duration_seconds=frames / rate,
    sample_frames=frames, per_second=seconds, final_all_zero_tail_start_frame=tail_start,
    final_all_zero_tail_start_seconds=tail_start / rate,
    final_all_zero_tail_frames=frames - tail_start,
    final_all_zero_tail_duration_seconds=(frames - tail_start) / rate,
    final_native_endpoint=endpoint,
    final_native_title_state=endpoint == dict(scene=1, match_active=0, console_screen=0, selected_players=0),
    listening_performed=False, musical_correctness_evaluated=False,
    scope="Exact PCM values during this return recording and its final native state only; no claim about soundtrack semantics or an exact video transition time.")
if a.output.exists():
    raise ValueError("Use a new output report")
a.output.write_text(json.dumps(result, indent=2) + "\n")
print(json.dumps(result))
