# Recuperar el proyecto y reconstruir los discos

## 1. Qué conserva este repositorio

El código fuente, los scripts, los contratos de hardware, los mapas de memoria, los manifiestos de parches, las comprobaciones y el historial técnico están versionados. `docs/source_manifest.json` registra el SHA-256 de los archivos de este checkpoint. Los informes de las ejecuciones anteriores conservan sus rutas y hashes originales como evidencia histórica.

Los binarios que contienen ROM, BIOS o recursos del juego se reconstruyen con los archivos locales indicados abajo. El checkpoint completo de trabajo R03 también se guardó por separado; su nombre y huella están en `docs/checkpoints.json`. Los informes conservados aquí permiten comprobar la identidad de cada disco y estado original cuando se dispone de ese checkpoint.

## 2. Requisitos

Entorno de referencia: Linux x86-64, Python 3.10 o posterior, `make`, compiladores de host `cc`/`c++`, `readelf` y el SH GCC 8.2.0 incluido en el SDK suministrado. La conversión del disco usa las herramientas del SDK y PyCdlib 1.22.0.

Desde la raíz del checkout:

```sh
python3 -m pip install --target cd_environment/python_deps -r requirements.txt
python3 tools/check_sources.py
```

Las pruebas de host no necesitan ROM, BIOS ni el SDK. Las herramientas históricas para imágenes previas o archivos 7z necesitan, respectivamente, Pillow o py7zr; no son necesarias para reconstruir el lanzador actual.

## 3. Archivos de entrada

| Entrada | Identidad verificada |
|---|---|
| ZIP de World Cup completo | Cinco chips: `epr20819.24`, `mpr20821.12`, `mpr20822.13`, `mpr20823.14`, `mpr20824.15` |
| `joengine-2026.7(1).zip` | SHA-256 `f3e6de2bb77660daa87d77068de1f6335a96b367373b8c76a302d1b371b46532` |
| Mednafen 1.32.1 AppImage suministrado | SHA-256 `954e3b0038b5cc7bd1ca1dd0717075d07e0f0f2f97e82c693f728925589069c1` |
| BIOS Saturn `mpr-17933` suministrada | SHA-256 `96e106f740ab448cf89f0dd49dfbac7fe5391cb6bd6e14ad5e3061c13330266f` |

Los chips aceptados y sus SHA-256 completos están en `tools/prepare_local.py` y `docs/input_manifest.json`. La variante World Soccer usa un programa diferente y se rechaza. Un ZIP puede tener otra compresión: se verifican los chips descomprimidos, no solo la huella del contenedor.

Primero se puede verificar todo sin escribir:

```sh
python3 tools/prepare_local.py \
  --rom-zip /ruta/twcup98-completo.zip \
  --sdk-archive /ruta/joengine-2026.7.zip \
  --appimage /ruta/Mednafen.AppImage \
  --bios /ruta/mpr-17933.bin \
  --verify-only
```

Repite el comando sin `--verify-only` para preparar el entorno. Se extraen solo los archivos seleccionados del SDK, se prepara el emulador, se escriben los cinco chips en `intake_r02/recovered/`, se exportan los 234 recursos delimitados y se generan los importadores originales. Un chip o BIOS existente con contenido diferente produce un error.

La preparación del SDK reemplaza sus archivos extraídos con las versiones del archivo suministrado; conserva cualquier modificación local del SDK antes de repetir esa parte. Los metadatos de autoría del CD se conservan en `cd_metadata/` y se copian durante la preparación.

Con el SDK ya preparado, bastan `--rom-zip` y, si hace falta, `--bios`. El script no descarga datos y no modifica el ZIP fuente.

## 4. Compilar el lanzador del programa original

La configuración ejecutada en run03 es:

```sh
python3 native_cd_r03/original_boot/build_original.py \
  --retail-handoff --game-adapters --native-input --region-word 0x4000
```

La siguiente configuración añade los servicios acotados de respaldo y el reloj compartido:

```sh
python3 native_cd_r03/original_boot/build_original.py \
  --retail-handoff --game-adapters --native-input --native-backup \
  --region-word 0x4000
```

La configuración actual combina la adaptación RTC, la retención de START, las marcas de tiempo y el muestreo de mandos antes de INTBACK:

```sh
python3 native_cd_r03/original_boot/build_original.py \
  --retail-handoff --game-adapters --native-input --native-backup \
  --region-word 0x4000 --rtc-guard-trace --rtc-io-rebase \
  --start-edge-latch --timing-begin --input-before-intback
```

`--rtc-io-rebase` activa automáticamente el informe compacto y exige el perfil completo de respaldo nativo. Sin latch usa v3/208; `--start-edge-latch` exige entrada nativa y activa v4/208, conservando los flancos pendientes en el campo R1 hasta una parada terminal. El perfil actual combina ambas opciones. La configuración histórica sin RTC corresponde al diagnóstico del borrado. Los stubs actuales se enlazan por nombre y solo permanecen los necesarios; los manifiestos anteriores con tabla indexada siguen siendo legibles.

Comprueba en [ESTADO.md](ESTADO.md) cuál es el último resultado realmente capturado con esos argumentos. La presencia de una opción o de código compilable no demuestra por sí sola que el motor haya ejecutado ese camino.

`--timing-begin` exige respaldo nativo y enlaza las marcas `0x688/0x00/0x10/0x11`. Usa el reloj y el error existentes mediante alias comprobados; los demás comandos conservan una parada registrada. El perfil actual llega al partido. `--input-before-intback` exige entrada nativa, modifica solo el bloque de orden de llamadas del programa original y no añade una macro ni código al kernel. No exige por sí solo RTC o START. La configuración completa mostrada es la que acompaña los estados run16–run23; usa siempre el manifiesto de su disco.

El build compila el kernel residente y la transición, prepara el programa parcheado, crea la imagen y ejecuta la verificación del disco. Las salidas están en `native_cd_r03/original_boot/`: `game.bin`, `game.cue`, `build_report.json`, `payload_manifest.json` y `disc_verification.json`. `JO_SDK_DIR` permite indicar otra ubicación del mismo SDK para este build; algunos scripts históricos de auditoría esperan la ruta canónica.

La construcción sin opciones conserva la parada deliberada en `0x628`, útil como prueba de entrada. Las revisiones actuales de la herramienta pueden producir direcciones de residentes o hashes de disco distintos a las capturas antiguas; utiliza los nuevos manifiestos correspondientes al nuevo disco. Los manifiestos históricos no deben sobrescribirse para hacerlos coincidir con una reconstrucción.

## 5. Ejecutar y verificar

El capturador de estado evita crear una película grande. Usa un directorio nuevo para cada ejecución:

```sh
python3 native_cd_r03/tools/run_state.py \
  native_cd_r03/original_boot/game.cue \
  --out-dir local_runs/original_run01 --seconds 25

python3 native_cd_r03/original_boot/inspect_state.py \
  --help

python3 native_cd_r03/tools/inspect_original.py \
  local_runs/original_run01 \
  --build-dir native_cd_r03/original_boot \
  --expect-slot 0x0600063c
```

El `--expect-slot` mostrado corresponde a run03, sin respaldo nativo. Para otra configuración usa el servicio observado, siguiendo el informe del kernel y la inspección del estado. No conviertas una parada desconocida en éxito para satisfacer el verificador.

Para el perfil RTC actual, usa una captura prolongada y su verificador específico:

```sh
python3 native_cd_r03/original_boot/run_state_extended.py \
  native_cd_r03/original_boot/game.cue \
  --out-dir local_runs/rtc_boot --seconds 110
python3 native_cd_r03/tools/verify_rtc_progress.py \
  local_runs/rtc_boot --build-dir native_cd_r03/original_boot
```

Una continuación conserva disco/BIOS/estado y comprueba que se ha reanudado el checkpoint:

```sh
python3 native_cd_r03/original_boot/run_state_extended.py \
  native_cd_r03/original_boot/game.cue --resume-run local_runs/rtc_boot \
  --out-dir local_runs/rtc_continue --seconds 20
```

La inyección de botones y sus límites se documentan en `native_cd_r03/boot_analysis/input_injection/README.md`. Los vídeos cortos pueden crecer mucho por el formato de grabación del emulador; usa preferentemente estados sin vídeo para las esperas largas y conserva cada fallo de captura como tal.

Para reproducir el inicio P1 y la parada histórica de `run13`, usa las fuentes del commit `80534fbbb92c8c1d2995f4a40968ec44b363c098` o su complemento binario START. Ese perfil tiene START y RTC, pero no `--timing-begin`. Compila el inyector SDL y ejecútalo desde un arranque nuevo:

```sh
python3 native_cd_r03/boot_analysis/input_injection/build_verify.py
python3 native_cd_r03/original_boot/run_state_extended.py \
  native_cd_r03/original_boot/game.cue \
  --out-dir local_runs/start_fresh --seconds 180 \
  --input-preload native_cd_r03/boot_analysis/input_injection/build/libtwc_sdl_input.so \
  --input-script native_cd_r03/boot_analysis/input_injection/coin_start_fresh180.events
python3 native_cd_r03/boot_analysis/input_injection/verify_start_acceptance.py \
  local_runs/start_fresh --build-dir native_cd_r03/original_boot \
  --expect coins0=1 --expect credits_awarded=1 --expect starts0=1 \
  --expect starts1=0 --expect credits=0 --expect selected_players=1 \
  --expect-slot 0x06000688 --output local_runs/start_fresh/start_acceptance.json
```

La parada `0x688` del checkpoint histórico `run13` es el servicio de tiempo pendiente tras un inicio correcto. El verificador de progreso activo debe rechazar esa fase terminal; el verificador de aceptación comprueba la transacción y comunica la dependencia siguiente por separado. Un build posterior con `0x688` adaptado tendrá otro resultado esperado y debe usar sus propias pruebas.

Con el perfil actual de marcas de tiempo, usa el mismo horario `coin_start_fresh180.events` en un directorio nuevo y comprueba la ejecución activa y las marcas observadas:

```sh
python3 native_cd_r03/tools/verify_rtc_progress.py \
  local_runs/timing_fresh --build-dir native_cd_r03/original_boot
python3 native_cd_r03/boot_analysis/native_backup/timing_begin/inspect_capture.py \
  local_runs/timing_fresh --build-dir native_cd_r03/original_boot \
  --require-begins 0 16 --output local_runs/timing_fresh/timing_verification.json
```

El horario `coin_start_controls_fresh180.events` añade derecha y A en el mismo arranque. La observación negativa `run15` corresponde al disco anterior `c18ce573…`, sin `--input-before-intback`; el mismo horario no debe presentarse como reproducción de ese fallo con el disco nuevo. `right_hold_diagnostic.events` termina su captura antes de la liberación programada: se utiliza solo para observar el mando mantenido y debe producir validación de entrada incompleta. No se presenta como una secuencia completa de botones.

El capturador de vídeo escribe ahora el MOV temporal en `/tmp` (configurable con `--movie-dir`), conserva el recibo del estado antes de convertir y registra cualquier fallo de conversión. El límite de duración sigue siendo breve; el MP4 no acredita por sí solo la continuidad ni la recepción del mando.

El capturador configura BIOS retail, cartucho `none`, región NA y sonido desactivado para esta prueba. Esto verifica ejecución de código; no acredita audio audible ni funcionamiento en MODE físico. Antes de reconstruir otra imagen, conserva el disco, el estado capturado, el kernel y sus manifiestos juntos para poder verificarlos después.

## 6. Reconstruir las pruebas gráficas y de CD

Después de `prepare_local.py`:

```sh
python3 cd_environment/build_project.py native_cd_r03/runtime
python3 native_cd_r03/tools/verify_disc.py native_cd_r03/runtime \
  --output native_cd_r03/runtime/disc_verification.json

python3 cd_environment/build_project.py native_cd_r03/direct_cd_probe
python3 native_cd_r03/tools/verify_disc.py native_cd_r03/direct_cd_probe \
  --output native_cd_r03/direct_cd_probe/disc_verification.json
```

La prueba gráfica usa los importadores SH-2 originales para el logo y título. La prueba de CD realiza una lectura directa después de tomar posesión del controlador. No vuelvas a llamar GFS/Jo FS después de esa transición.

## 7. Repetir auditorías de firmware

Las compilaciones normales usan los contratos ya auditados. Para repetir las auditorías que inspeccionan bytes del firmware ST-V, añade `--stv-bios-zip /ruta/stvbios.zip` a `prepare_local.py`. Solo se aceptan las dos BIOS con las huellas fijadas en el script. Esos archivos sirven de referencia para análisis; el CD se arranca con BIOS Saturn retail.

El desensamblador de análisis se reconstruye desde las fuentes MAME conservadas:

```sh
c++ -std=c++17 -O2 -Iresearch_hw/dasm \
  research_hw/dasm/main.cpp research_hw/dasm/sh_dasm.cpp \
  -o research_hw/dasm/sh2_dasm

python3 native_cd_r03/boot_analysis/native_input/build_verify.py
python3 native_cd_r03/asset_tools/stv_services/build_bridge.py
python3 native_cd_r03/boot_analysis/native_backup/build_verify.py
```

Las auditorías del archivo truncado y del ZIP auxiliar conservan sus entradas y resultados históricos; no es necesario repetirlas para construir con los cinco chips completos.

## 8. Recuperar los estados exactos de esta investigación

El complemento privado `TecmoWorldCup98_R03_EjecucionOriginal_20261129.zip` contiene los discos y estados posteriores que acompañan las fuentes publicadas. Su identidad está en `docs/checkpoints.json`; incluye dos BIN/CUE, kernels exactos y estados run03–run07. No contiene BIOS ni SDK.

Para colocar sus rutas de `original_boot/` junto al código del checkout, extráelo dentro de `native_cd_r03/`. Conserva antes cualquier build propio que difiera. Para comprobar el último estado íntegro restaurado:

```sh
python3 native_cd_r03/tools/inspect_original.py \
  native_cd_r03/original_boot/evidence/run07 \
  --build-dir native_cd_r03/original_boot

python3 native_cd_r03/boot_analysis/rtc_guard/diagnose.py
```

El primer comando comprueba la identidad del kernel, el disco y los parches observados; el segundo reconstruye la condición RTC desde la ROM verificada y los estados capturados. El fallo run06 se conserva para diagnóstico y no debe presentarse como una prueba aprobada. Las capturas se hicieron en arranques independientes de la misma imagen; no forman una única sesión reanudada.
