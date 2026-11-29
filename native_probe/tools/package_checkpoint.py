#!/usr/bin/env python3
"""Package an explicit allowlist of R01 source, diagnostic disc and evidence.

No source ROM archive, full ROM chip, BIOS, SDK, emulator or faulty test image is
included. Private transformed helper payloads total 182 bytes and are on the CD.
"""
from pathlib import Path
import hashlib
import json
import shutil
import zipfile

ROOT = Path(__file__).resolve().parents[2]
NAME = "TecmoWorldCup98_Saturn_MODE_CD_R01_Diagnostico_20261129"
DEST = ROOT / "deliverables" / NAME
ZIP = DEST.with_suffix(".zip")


def copy(source, destination=None):
    src = ROOT / source
    dst = DEST / (destination or source)
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)


def main():
    positive = json.loads((ROOT / "native_probe/evidence/run02/verified_execution.json").read_text())
    disc = json.loads((ROOT / "cd_environment/disc_validation/native_probe.json").read_text())
    negative_path = ROOT / "cd_environment/negative_probe/verification.json"
    negative = json.loads(negative_path.read_text())
    if not positive["ok"] or not disc["passed"] or not negative["passed"]:
        raise SystemExit("Validation gate failed; no checkpoint produced")
    if DEST.exists():
        shutil.rmtree(DEST)
    DEST.mkdir(parents=True)

    # Preserve the original analysis/source tools with their original notices.
    previous = ROOT / "deliverables/TecmoWorldCup98_Saturn_R00_20261129.zip"
    if previous.exists():
        with zipfile.ZipFile(previous) as archive:
            for member in archive.namelist():
                relative = Path(*Path(member).parts[1:])
                if relative.parts[0] not in ("research_hw", "research_prior"):
                    continue
                target = DEST / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(archive.read(member))
    else:
        # Repackaging an unpacked R01 can reuse the included reference sources.
        # Recovered ROMs and compiled host programs have no allowed suffix.
        for folder in ("research_hw", "research_prior"):
            for item in (ROOT / folder).rglob("*"):
                if not item.is_file() or "recovered" in item.relative_to(ROOT).parts:
                    continue
                if item.suffix in (".py", ".md", ".json", ".txt", ".cpp", ".h") or item.name.startswith("LICENSE"):
                    copy(item.relative_to(ROOT))

    for item in (ROOT / "native_probe").rglob("*"):
        relative = item.relative_to(ROOT / "native_probe")
        if not item.is_file() or "__pycache__" in relative.parts:
            continue
        if relative.parts[0] in ("build", "evidence", "cd"):
            continue
        if item.suffix in (".c", ".h", ".s", ".py", ".md", ".json") or item.name == "makefile":
            copy(item.relative_to(ROOT))
    for name in ("game.elf", "game.raw", "game.map", "game.ip.bin", "game.iso.meta.json"):
        copy(Path("native_probe") / name)
    for name in ("game.bin", "game.cue"):
        copy(Path("native_probe") / name, Path("disc") / name)
    for name in ("MATINIT.BIN", "FLAGSET.BIN"):
        copy(Path("native_probe/cd") / name)
    for name in ("compile.log", "final_compile.log", "payloads.json"):
        copy(Path("native_probe/build") / name)
    for name in ("frame.png", "capture.mp4", "run.json", "verified_execution.json",
                 "input_artifacts.json", "mednafen.log"):
        copy(Path("native_probe/evidence/run02") / name, Path("evidence/positive") / name)

    for item in (ROOT / "cd_analysis").iterdir():
        if item.is_file() and item.suffix in (".py", ".md", ".json", ".txt"):
            copy(item.relative_to(ROOT))
    for name in ("README.md", "setup_sdk.py", "build_project.py", "run_headless.py",
                 "read_state_memory.py", "audit_disc.py", "make_negative_disc.py", "bin/mkisofs"):
        copy(Path("cd_environment") / name)
    copy("cd_environment/disc_validation/native_probe.json", "evidence/disc_validation.json")
    copy("cd_environment/negative_probe/verification.json", "evidence/negative/verification.json")
    copy("cd_environment/negative_probe/mutation.json", "evidence/negative/mutation.json")
    copy("cd_environment/negative_probe/evidence/run01/frame.png", "evidence/negative/frame.png")
    copy("cd_environment/negative_probe/evidence/run01/run.json", "evidence/negative/run.json")
    copy("cd_environment/sdk/joengine-2026.7/LICENSE", "third_party/JoEngine_LICENSE.txt")

    status = {
        "checkpoint": "R01", "date": "2026-11-29", "target": "Saturn MODE/CD",
        "kind": "Native original-helper diagnostic, not full-game boot",
        "disc": disc["images"], "emulated_execution": positive,
        "negative_payload_test_passed": negative["passed"],
        "host_test_counts": {"payload_preparation": 5, "C_verifier_checks": 18, "catalog": 6},
        "independent_static_review": "No blocking helper ABI, relocation or loader integration issue found",
        "physical_saturn_mode_tested": False, "full_game_booted": False,
        "missing_input": {"name": "mpr20824.15", "bytes": 4194304,
                          "crc32": "4cf18a25", "sha1": "310961a5f114fea8938a3f514dffd5231e910a5a"},
        "catalog_counts": {"complete": 198, "partial": 1, "missing": 35, "unsized_final_record": 1},
        "raw_autosaves_included": False,
        "reproduction_note": "Recreate captures from supplied ROM/BIOS/SDK with documented commands. Selected RAM evidence is included; full machine states and full source chips are excluded.",
    }
    (DEST / "STATUS.json").write_text(json.dumps(status, indent=2) + "\n")
    (DEST / "README_ES.md").write_text(
        "# Tecmo World Cup '98 — Saturn MODE/CD — R01\n\n"
        "**Primer disco de diagnóstico nativo, probado en Mednafen. El juego completo todavía no arranca.**\n\n"
        "## Empezar\n\n"
        "- Disco compilado: `disc/game.cue` y `disc/game.bin`, juntos en la misma carpeta.\n"
        "- Guía completa, límites y reproducción: [native_probe/README.md](native_probe/README.md).\n"
        "- Captura real: [evidence/positive/frame.png](evidence/positive/frame.png); vídeo: `evidence/positive/capture.mp4`.\n"
        "- Verificación de memoria: `evidence/positive/verified_execution.json`.\n"
        "- Validación de sectores, archivos y RAM: `evidence/disc_validation.json`.\n"
        "- Rechazo de un archivo alterado sin ejecutar instrucciones originales: `evidence/negative/verification.json`.\n"
        "- Catálogo y contrato del lector: [cd_analysis/README.md](cd_analysis/README.md).\n\n"
        "## Resultado\n\n"
        "Dos pasadas automáticas leen los archivos del CD y completan diez llamadas a rutinas SH-2 originales. "
        "La matriz, los cuatro casos de flags, el contexto GBR/SP/SR y las zonas de protección de memoria pasan. "
        "La captura y una lectura independiente de RAM confirman el resultado. La prueba funciona sin expansión de RAM en el emulador. "
        "No se ha probado en Saturn/MODE físico.\n\n"
        "## Entrada que sigue faltando\n\n"
        "`mpr20824.15`, 4.194.304 bytes, CRC32 `4cf18a25`, SHA-1 "
        "`310961a5f114fea8938a3f514dffd5231e910a5a`. El ZIP actual sigue truncado. "
        "El catálogo tiene 198 recursos completos en chips verificados, uno parcial, 35 ausentes y un registro final sin tamaño. "
        "Los bytes protegidos todavía necesitan validar el descifrado.\n\n"
        "## Contenido y procedencia\n\n"
        "El paquete conserva el código nuevo, herramientas y análisis anteriores necesarios, "
        "ELF/mapa, disco y evidencias. No incluye las ROM completas, las BIOS ni el SDK/emulador completos. "
        "El disco sí contiene los 182 bytes de fragmentos originales transformados desde el programa aportado, "
        "además del cargador compilado con Jo Engine. Su aviso MIT está en `third_party/JoEngine_LICENSE.txt`; "
        "las fuentes de referencia conservan sus avisos junto a ellas.\n\n"
        "`SHA256SUMS.txt` permite comprobar los archivos del paquete. `STATUS.json` recoge el estado técnico.\n"
    )
    lines = []
    for item in sorted(DEST.rglob("*")):
        if item.is_file():
            lines.append(f"{hashlib.sha256(item.read_bytes()).hexdigest()}  {item.relative_to(DEST).as_posix()}")
    (DEST / "SHA256SUMS.txt").write_text("\n".join(lines) + "\n")
    with zipfile.ZipFile(ZIP, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for item in sorted(DEST.rglob("*")):
            if item.is_file():
                archive.write(item, Path(NAME) / item.relative_to(DEST))
    with zipfile.ZipFile(ZIP) as archive:
        error = archive.testzip()
        if error:
            raise ValueError(f"Bad checkpoint ZIP member: {error}")
        count = len(archive.infolist())
    print(json.dumps({"file": str(ZIP), "bytes": ZIP.stat().st_size,
                      "sha256": hashlib.sha256(ZIP.read_bytes()).hexdigest(), "files": count}))


if __name__ == "__main__":
    main()
