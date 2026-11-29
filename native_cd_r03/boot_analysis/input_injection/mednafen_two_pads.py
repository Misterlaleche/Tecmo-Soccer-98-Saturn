#!/usr/bin/env python3
"""Launch the supplied Mednafen with a separate, recorded P2 keyboard profile.

Pass this executable as the capture runner's --mednafen argument. Set
TWC_MEDNAFEN_REAL to the real AppRun executable. A fresh home also requires
TWC_TWO_PAD_BASE_CONFIG, an explicit previously captured mednafen.cfg; a resume
uses its copied destination config. Source checkpoints are never edited here.
"""
import hashlib
import json
import os
from pathlib import Path
import re
import sys


P2 = {"ls": 104, "start": 105, "a": 106, "b": 107, "c": 108,
      "up": 109, "down": 110, "left": 111, "right": 112}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    runtime = os.environ.get("TWC_MEDNAFEN_REAL")
    if not runtime:
        raise ValueError("Set TWC_MEDNAFEN_REAL to the real Mednafen AppRun executable")
    real = Path(runtime).resolve(strict=True)
    if real == Path(__file__).resolve() or not real.is_file() or not os.access(real, os.X_OK):
        raise ValueError("TWC_MEDNAFEN_REAL must be a separate executable")
    if not os.environ.get("MEDNAFEN_HOME"):
        raise ValueError("MEDNAFEN_HOME must identify a new capture destination")
    home = Path(os.environ["MEDNAFEN_HOME"]).resolve(strict=True)
    config = home / "mednafen.cfg"
    source = config
    configuration_source = "existing_destination_config"
    if not config.is_file():
        reference = os.environ.get("TWC_TWO_PAD_BASE_CONFIG")
        if not reference:
            raise ValueError("A fresh destination requires TWC_TWO_PAD_BASE_CONFIG for a hotkey collision check")
        source = Path(reference).resolve(strict=True)
        configuration_source = "copied_reference_config"
    configs = [source]
    if (home / "ss.cfg").is_file():
        configs.append(home / "ss.cfg")
    configs.extend(sorted(path for path in (home / "pgconfig").rglob("*") if path.is_file()))
    collisions = []
    multitaps = []
    for path in configs:
        for line in path.read_text().splitlines():
            fields = line.strip().split(None, 1)
            if len(fields) != 2 or fields[0].startswith(("#", ";")):
                continue
            key, value = fields
            if key in ("ss.input.sport1.multitap", "ss.input.sport2.multitap") and value != "0":
                multitaps.append(key)
            if key.startswith("command.") or key.startswith("ss.input.port1.gamepad."):
                codes = {int(code) for code in re.findall(r"\bkeyboard\s+\S+\s+(\d+)", value)}
                if codes.intersection(P2.values()):
                    collisions.append({"config": str(path), "setting": key, "value": value})
    if collisions:
        raise ValueError("P2 scancode collision with a command or P1 mapping: " + json.dumps(collisions))
    if multitaps:
        raise ValueError("The two direct-pad profile requires both Saturn multitaps disabled")
    if any(argument.startswith(("-ss.input.", "-command.")) for argument in sys.argv[1:]):
        raise ValueError("Controller/command options conflict with the audited two-pad profile")
    arguments = ["-ss.input.port2", "gamepad"]
    for control, scancode in P2.items():
        arguments.extend(["-ss.input.port2.gamepad." + control, "keyboard 0x0 " + str(scancode)])
    for control in ("x", "y", "z", "rs"):
        arguments.extend(["-ss.input.port2.gamepad." + control, ""])
    command = [str(real), *arguments, *sys.argv[1:]]
    receipt = {
        "schema": 1, "profile": "twc_p2_f13_f21", "configuration_source": configuration_source,
        "config_before_sha256": digest(source), "config_reference": str(source),
        "configs_checked": [{"path": str(path), "sha256": digest(path)} for path in configs],
        "command_collisions": collisions, "second_pad_scancodes": P2,
        "disabled_second_pad_controls": ["x", "y", "z", "rs"],
        "real_executable": str(real), "real_executable_sha256": digest(real),
        "wrapper_sha256": digest(Path(__file__)), "actual_argv": command,
        "scope": "Requested host bindings; verify the saved configuration and actual native state after capture.",
    }
    # Exclusive creation preserves historical metadata even if accidentally reused.
    with (home / "two_pad_launcher.json").open("x") as handle:
        json.dump(receipt, handle, indent=2)
        handle.write("\n")
    if configuration_source == "copied_reference_config":
        with config.open("xb") as handle:
            handle.write(source.read_bytes())
    os.execv(str(real), command)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as error:
        print("two-pad launcher: " + str(error), file=sys.stderr)
        raise SystemExit(2)
