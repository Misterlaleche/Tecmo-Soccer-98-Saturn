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
P2_SETTINGS = {"ss.input.port2": "gamepad",
               **{"ss.input.port2.gamepad." + key: "keyboard 0x0 " + str(value)
                  for key, value in P2.items()},
               **{"ss.input.port2.gamepad." + key: "" for key in ("x", "y", "z", "rs")}}
# Same filename contract as the capture runners; a fresh reference is first
# read here, so it must be checked before it is copied into the destination.
CAPTURE_FILENAMES = {"filesys.fname_state": "%f.%M%X", "filesys.fname_sav": "%f.%M%x",
                     "filesys.fname_savbackup": "%f.%m%z%p.%x"}
CAPTURE_OVERLAY_PATHS = {"filesys.path_state", "filesys.path_sav", "filesys.path_savbackup",
                         "path_state", "path_sav"}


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
    pgconfig = (home / "pgconfig").resolve()
    forwarded = sys.argv[1:]
    for index, argument in enumerate(forwarded):
        # Mednafen accepts both -setting and --setting with a separate value.
        option = argument.lstrip("-") if argument.startswith("-") else ""
        if option.startswith(("ss.input.", "command.")):
            raise ValueError("Controller/command options conflict with the audited two-pad profile")
        if option == "ovconfig":
            raise ValueError("ovconfig cannot load an unchecked controller/command configuration")
        if option == "filesys.path_pgconfig":
            value = forwarded[index + 1] if index + 1 < len(forwarded) else ""
            if not Path(value).is_absolute() or Path(value).resolve() != pgconfig:
                raise ValueError("filesys.path_pgconfig must name the audited destination pgconfig directory")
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
    for config_index, path in enumerate(configs):
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            fields = line.strip().split(None, 1)
            if not fields or fields[0].startswith(("#", ";")):
                continue
            key, value = fields[0], fields[1] if len(fields) == 2 else ""
            if key in CAPTURE_FILENAMES and value != CAPTURE_FILENAMES[key]:
                raise ValueError("Capture requires the standard filename template: " + str(path) + ": " + key)
            # Module/game overlays load at higher priority than CLI settings.
            # The main/reference config is lower priority and is overridden below.
            if config_index > 0:
                if key in CAPTURE_OVERLAY_PATHS:
                    raise ValueError("Overlay can redirect capture files: " + str(path) + ": " + key)
                if key == "ss.input.port2" or key.startswith("ss.input.port2.gamepad."):
                    if P2_SETTINGS.get(key) != value:
                        raise ValueError("Overlay setting conflicts with the fixed P2 profile: " + str(path) + ": " + key)
                if key == "filesys.path_pgconfig":
                    if not Path(value).is_absolute() or Path(value).resolve() != pgconfig:
                        raise ValueError("Overlay cannot redirect filesys.path_pgconfig outside the audited directory")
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
    arguments = ["-filesys.path_pgconfig", str(pgconfig)]
    for setting, value in P2_SETTINGS.items():
        arguments.extend(["-" + setting, value])
    command = [str(real), *arguments, *forwarded]
    receipt = {
        "schema": 1, "profile": "twc_p2_f13_f21", "configuration_source": configuration_source,
        "config_before_sha256": digest(source), "config_reference": str(source),
        "configs_checked": [{"path": str(path), "sha256": digest(path)} for path in configs],
        "audited_pgconfig_directory": str(pgconfig),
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
