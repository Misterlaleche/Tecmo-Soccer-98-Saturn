#!/usr/bin/env python3
"""Extended state-only execution of a frozen original-program CD; no movie is recorded."""
from pathlib import Path
import argparse
import hashlib
import json
import os
import signal
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "cd_environment"))
from run_headless import disc_inputs


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("cue", type=Path)
    p.add_argument("--out-dir", type=Path, required=True)
    p.add_argument("--seconds", type=float, default=30)
    p.add_argument("--bios", type=Path, default=ROOT / "project_sources/02-mpr-17933-2-.bin")
    p.add_argument("--mednafen", type=Path, default=ROOT / "cd_environment/mednafen/AppDir/AppRun")
    a = p.parse_args()
    if not 1 <= a.seconds <= 180:
        p.error("Use 1..180 seconds")
    cue, out, bios = a.cue.resolve(), a.out_dir.resolve(), a.bios.resolve()
    state = out / "emulator_state"
    state.mkdir(parents=True, exist_ok=False)
    before, cue_hash, bios_hash = disc_inputs(cue), digest(cue), digest(bios)
    command = [str(a.mednafen.resolve()), "-video.driver", "softfb", "-sound", "0", "-autosave", "1",
               "-ss.region_autodetect", "0", "-ss.region_default", "na", "-ss.bios_na_eu", str(bios),
               "-ss.cart", "none", str(cue)]
    env = dict(os.environ, MEDNAFEN_HOME=str(state), SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy")
    start = time.monotonic()
    reason = "exited"
    with (out / "mednafen.log").open("w") as log:
        process = subprocess.Popen(command, cwd=out, env=env, stdout=log, stderr=subprocess.STDOUT)
        try:
            deadline = start + a.seconds
            while True:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise subprocess.TimeoutExpired(command, a.seconds)
                try:
                    process.wait(timeout=min(10.0, remaining))
                    break
                except subprocess.TimeoutExpired:
                    if time.monotonic() >= deadline:
                        raise
        except subprocess.TimeoutExpired:
            reason = f"SIGINT after {a.seconds:g} seconds"
            process.send_signal(signal.SIGINT)
            try:
                process.wait(timeout=8)
            except subprocess.TimeoutExpired:
                reason += "; SIGTERM required"
                process.terminate()
                process.wait(timeout=5)
    after = disc_inputs(cue)
    saves = [dict(path=str(s), bytes=s.stat().st_size, sha256=digest(s)) for s in state.rglob("*.mca")]
    same = before == after and cue_hash == digest(cue) and bios_hash == digest(bios)
    result = dict(argv=command, wall_seconds=round(time.monotonic() - start, 3), exit_code=process.returncode,
                  end_reason=reason, cue_sha256=cue_hash, bios_sha256=bios_hash,
                  input_images_before_run=before, input_images_after_run=after,
                  inputs_unchanged_during_run=same, autosaves=saves,
                  capture_mode="Actual Mednafen machine-state capture, no video recorder",
                  scope="Emulator execution only. Independent state verification is a separate step. Sound disabled.")
    (out / "run.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(dict(report=str(out / "run.json"), exit_code=process.returncode, autosaves=len(saves), inputs_unchanged=same)))
    raise SystemExit(0 if process.returncode == 0 and saves and same else 1)


if __name__ == "__main__":
    main()
