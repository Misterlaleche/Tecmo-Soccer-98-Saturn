# Recuperar el proyecto y reconstruir los discos

## 1. Qué conserva este repositorio

El código fuente, los scripts, los contratos de hardware, los mapas de memoria, los manifiestos de parches, las comprobaciones y el historial técnico están versionados. `docs/source_manifest.json` registra el SHA-256 de los archivos de este checkpoint. Los informes de las ejecuciones anteriores conservan sus rutas y hashes originales como evidencia histórica.

Los binarios que contienen ROM, BIOS o recursos del juego se reconstruyen con los archivos locales indicados abajo. El checkpoint completo de trabajo R03 también se guardó por separado; su nombre y huella están en `docs/checkpoints.json`. Los informes conservados aquí permiten comprobar la identidad de cada disco y estado original cuando se dispone de ese checkpoint.

La ampliación de [sesiones sucesivas y P2](VALIDACION_SESIONES_Y_P2.md) reutiliza
el candidato v5 exacto y añade un suplemento de estados. Para revalidar el cierre,
extrae también el archivo padre de 32 estados, conserva sus manifiestos/kernel
y usa `verify_session_delta.py close` con `--baseline-run` apuntando a
`recovered/repeat_late`, el estado final `recovered/repeat_close`, `--build-dir`
al `native_cd_r03/original_boot` del padre y `--epr` al programa original
verificado. El informe de salida debe quedar fuera de las capturas. No cambies
los recibos históricos para adaptar sus rutas; los inspectores reciben las
ubicaciones actuales y comprueban la relación por hashes.

## 2. Requisitos

Entorno de referencia: Linux x86-64, Python 3.10 o posterior, `make`, compiladores de host `cc`/`c++`, `readelf` y el SH GCC 8.2.0 incluido en el SDK suministrado. La conversión del disco usa las herramientas del SDK y PyCdlib 1.22.0. Las capturas de vídeo/audio requieren además ffmpeg y ffprobe; las comprobaciones de fuente no los necesitan.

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

La configuración actual combina el arranque temporal, el servicio de tiempo completo, la adaptación RTC, la retención de A/B/C/START y el muestreo previo a INTBACK:

```sh
python3 native_cd_r03/original_boot/build_original.py \
  --retail-handoff --game-adapters --native-input --native-backup \
  --region-word 0x4000 --rtc-guard-trace --rtc-io-rebase \
  --start-edge-latch --action-edge-latch --timing-full --transient-boot --input-before-intback
```

`--timing-full` exige respaldo nativo y es incompatible con `--timing-begin`. Implementa `0x688/00/01/10/11/20/21` sobre el reloj canónico y el estado existente del respaldo. `--transient-boot` mueve la inicialización de un solo uso a TRANSFER y conserva un stub residente; las exportaciones proceden del mismo ELF y se comprueban por separado. El perfil completo actual necesita ese espacio recuperado. La aserción de memoria sigue rechazando cualquier combinación que no quepa.

Este build produce un TRANSFER de 536 bytes, un kernel inicializado de 9.096 bytes y un fin residente en `0x06003c84`, con 124 bytes libres antes de la ventana privada. La inicialización debe probarse desde un **arranque nuevo**. No reanudes estados de una imagen anterior para validar la distribución nueva.

`--rtc-io-rebase` activa automáticamente los diagnósticos compactos y exige respaldo nativo. Sin latch usa v3/208. `--start-edge-latch` exige entrada nativa, activa diagnósticos compactos y usa v4/208; no exige RTC por sí mismo. Los campos R0/R1 del informe cuentan ajustes RTC y flancos START pendientes hasta una parada terminal. `--action-edge-latch` exige el perfil START y selecciona v5/208, con A/B/C/START en formato de juego y máscara `0x0f000f00` en el mismo offset 68. En fase terminal R0/R1 vuelven a ser registros. Sin la opción nueva se conserva v4. Los inspectores rechazan las mezclas. Véase [RETENCION_ACCIONES.md](RETENCION_ACCIONES.md).

`--input-before-intback` exige entrada nativa y reordena solo un bloque verificado de 60 bytes del programa original. No añade código al kernel ni exige por sí mismo RTC o START. Los stubs de servicios se enlazan por nombre y solo permanecen los necesarios; los manifiestos históricos con tabla indexada siguen siendo legibles.

La compatibilidad anterior permanece disponible: omitir `--action-edge-latch` reproduce KERNEL/TRANSFER/PROGRAM del checkpoint v4. El perfil de los primeros partidos también omite esa opción y usa la misma orden, sustituyendo `--timing-full --transient-boot` por `--timing-begin`. Se comprobó que su kernel y transición siguen coincidiendo byte a byte con la versión previa. Las configuraciones tempranas son:

```sh
# Run03 histórico: entrada nativa, sin respaldo ni adaptación RTC.
python3 native_cd_r03/original_boot/build_original.py \
  --retail-handoff --game-adapters --native-input --region-word 0x4000

# Perfil histórico que añade respaldo nativo.
python3 native_cd_r03/original_boot/build_original.py \
  --retail-handoff --game-adapters --native-input --native-backup \
  --region-word 0x4000
```

La construcción sin opciones conserva la parada deliberada en `0x628`. La presencia de una opción o de código compilable no demuestra que una captura haya ejecutado ese camino: consulta [ESTADO.md](ESTADO.md) y el manifiesto de la imagen correspondiente.

Las salidas están en `native_cd_r03/original_boot/`: `game.bin`, `game.cue`, `build_report.json`, `payload_manifest.json`, `disc_verification.json` y los payloads bajo `cd/`. El cargador valida los tamaños y FNV de PROGRAM, KERNEL y TRANSFER antes del traspaso. `JO_SDK_DIR` permite indicar otra ubicación del mismo SDK para este build; algunos scripts históricos esperan la ruta canónica.

Antes de reconstruir, conserva juntos la imagen, kernel, manifiestos y estados que quieras seguir inspeccionando. Las marcas de tiempo ISO pueden cambiar al repetir la construcción. No reemplaces manifiestos históricos para hacerlos coincidir con una reconstrucción nueva.

## 5. Ejecutar y verificar

### Arranque nuevo y estados sin película

El capturador de estado evita crear una película grande. Usa un directorio nuevo en cada ejecución. Para el perfil completo, el horario probado de moneda y START se ejecuta así:

```sh
python3 native_cd_r03/boot_analysis/input_injection/build_verify.py

python3 native_cd_r03/original_boot/run_state_extended.py \
  native_cd_r03/original_boot/game.cue \
  --out-dir local_runs/full_timing_fresh --seconds 180 \
  --input-preload native_cd_r03/boot_analysis/input_injection/build/libtwc_sdl_input.so \
  --input-script native_cd_r03/boot_analysis/input_injection/coin_start_fresh180.events

python3 native_cd_r03/tools/verify_rtc_progress.py \
  local_runs/full_timing_fresh --build-dir native_cd_r03/original_boot

python3 native_cd_r03/boot_analysis/native_backup/timing_full_inspection/inspect_capture.py \
  local_runs/full_timing_fresh --build-dir native_cd_r03/original_boot \
  --require-active --output local_runs/full_timing_fresh/timing_observation.json
```

El recibo SDL prueba entrega de eventos al emulador; la aceptación del juego se verifica por separado. La inyección y los verificadores de moneda, START, equipo y acciones se documentan en `native_cd_r03/boot_analysis/input_injection/README.md`. El horario anterior no elige un equipo ni acredita un partido por sí solo.

Una continuación conserva disco/BIOS/estado y comprueba que se reanudó el checkpoint:

```sh
python3 native_cd_r03/original_boot/run_state_extended.py \
  native_cd_r03/original_boot/game.cue \
  --resume-run local_runs/full_timing_fresh \
  --out-dir local_runs/full_timing_continue --seconds 20
```

El comando no equivale a un arranque nuevo. Cada directorio conserva su recibo, estado y verificaciones. No reanudes entre builds distintos aunque el nombre del CUE coincida.

### Verificar un cierre de tiempos

El inspector completo distingue integridad de una expectativa de cierre. Para acreditar un primer cierre desde un estado inmediatamente anterior con duraciones cero:

```sh
python3 native_cd_r03/boot_analysis/native_backup/timing_full_inspection/inspect_capture.py \
  local_runs/after_close \
  --baseline-run local_runs/before_close \
  --build-dir native_cd_r03/original_boot \
  --require-active --require-player1-close --require-session-close \
  --output local_runs/after_close/full_timing_close.json
```

Las rutas `before_close` y `after_close` deben ser capturas reales; el segundo estado tiene que ser una continuación directa verificada del primero. Solicita cada expectativa solo cuando corresponda al recorrido observado. Las peticiones anticipadas de cierre en `run30` y `run31` conservaron integridad pero fallaron sus expectativas; no se recategorizan como cierres aprobados.

El reloj final puede ser posterior al cierre. El inspector reconstruye condicionalmente el instante desde la marca y duración, bajo un único intervalo y un baseline de ceros; no existe una traza oculta de llamadas. Un resultado que solo pasa integridad no acredita los comandos de cierre.

Para una parada histórica, usa `native_cd_r03/tools/inspect_original.py` con el `--expect-slot` realmente esperado por esa imagen. Por ejemplo, `0x0600063c` corresponde a run03 sin respaldo y `0x06000688` a run13 sin el servicio de tiempo. El criterio de progreso activo debe rechazar una fase terminal aunque esa parada esperada sea evidencia útil.

### Vídeo breve y audio separado

Los vídeos breves sirven para observar la escena; las esperas largas deben usar estados sin película:

```sh
python3 native_cd_r03/tools/capture_resume.py \
  local_runs/full_timing_continue native_cd_r03/original_boot/game.cue \
  --out-dir local_runs/full_timing_video --seconds 1.5 --movie-dir /tmp
```

El MOV temporal puede ocupar mucho espacio. El capturador conserva el recibo del estado antes de convertir y registra los fallos. Un MP4 aislado no acredita continuidad ni aceptación del mando. `right_hold_diagnostic.events` termina antes de su liberación programada y se conserva como diagnóstico parcial, no como una secuencia de entrada completa.

Las capturas habituales de estado/vídeo usan BIOS retail, cartucho `none`, región NA y sonido desactivado. La herramienta de audio habilita expresamente PCM para una continuación neutral de entre uno y cinco segundos:

```sh
python3 native_cd_r03/tools/capture_audio_resume.py \
  local_runs/full_timing_continue native_cd_r03/original_boot/game.cue \
  --out-dir local_runs/full_timing_audio --seconds 2 --movie-dir /tmp
```

Usa los mismos hashes de disco/BIOS/estado, copia los archivos de estado y elimina una posible inyección de entrada heredada. Configura SDL dummy y registra `capture.wav`, un MOV temporal y `run.json`. `--keep-movie` conserva el MOV; sin esa opción se elimina solo después de validar la captura. `--bios` y `--mednafen` permiten indicar las rutas preparadas correspondientes.

`capture_validated` exige ejecución y continuación correctas, PCM16 de dos canales a 44.100 Hz, muestras no vacías y duración concordante entre WAV/MOV. Una captura silenciosa puede cumplir esas condiciones operativas: consulta también `audio.signal_classification` y `audio.nonzero_pcm_detected`. `varying_pcm` prueba una señal variable; no evalúa corrección musical, voces, efectos ni audio físico. Véase [CIERRE_Y_AUDIO.md](CIERRE_Y_AUDIO.md).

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

## 8. Recuperar estados exactos e históricos

El complemento v4 `TecmoWorldCup98_R03_Cierre_Audio_20261129.zip` corresponde a las fuentes `c153e2f16feb3a26b38e9232896645df898e9178`. Usa ese checkout y extrae el ZIP dentro de `native_cd_r03/`; conserva antes cualquier build propio. Sus 152 entradas incluyen el disco exacto, payloads/ELF, estados de las 17 capturas nuevas y medios originales. `RECUPERAR.md` dentro del ZIP detalla la restauración; su `MANIFEST.json` permite comprobar cada binario. Los recibos de ejecución y las fuentes permanecen en Git.

Consulta primero `docs/checkpoints.json` para identificar la imagen, fuentes y capturas del complemento que vas a recuperar. El índice `docs/evidence/full_timing_run_index.json` conserva el linaje del perfil nuevo. No mezcles sus estados con kernels o payloads de otro checkpoint.

El complemento histórico `TecmoWorldCup98_R03_EjecucionOriginal_20261129.zip` contiene los discos y estados posteriores que acompañan las fuentes publicadas. Su identidad está en `docs/checkpoints.json`; incluye dos BIN/CUE, kernels exactos y estados run03–run07. No contiene BIOS ni SDK.

Para colocar sus rutas de `original_boot/` junto al código del checkout, extráelo dentro de `native_cd_r03/`. Conserva antes cualquier build propio que difiera. Para comprobar el último estado íntegro restaurado:

```sh
python3 native_cd_r03/tools/inspect_original.py \
  native_cd_r03/original_boot/evidence/run07 \
  --build-dir native_cd_r03/original_boot

python3 native_cd_r03/boot_analysis/rtc_guard/diagnose.py
```

El primer comando comprueba la identidad del kernel, el disco y los parches observados; el segundo reconstruye la condición RTC desde la ROM verificada y los estados capturados. El fallo run06 se conserva para diagnóstico y no debe presentarse como una prueba aprobada. Las capturas se hicieron en arranques independientes de la misma imagen; no forman una única sesión reanudada.

## 8. Restaurar el candidato v5 ya ejecutado

`TecmoWorldCup98_Saturn_MODE_Candidato_v5_20261129.zip` contiene únicamente
la carpeta de juego `Saturn/TecmoWorldCup98_v5`, las instrucciones y hashes.
El BIN ejecutado tiene SHA-256
`c4127690f727b2f5c946ec4e04c3c1eb669c5a04d96d1237f306542ebf31560f`.

El complemento `TecmoWorldCup98_v5_Evidencia_20261129.tar.xz` conserva el
mismo BIN/CUE, payloads, ELF/mapas, metadatos del build y las 32 capturas
completas. No contiene las distribuciones de BIOS, ROM fuente, SDK o emulador.
Su `CHECKPOINT.json` identifica el commit de fuentes correspondiente. Extraer
este complemento sobre un checkout limpio de ese commit restaura las salidas
bajo `native_cd_r03/original_boot/` y los estados bajo
`local_runs/action_v5/`. Las rutas originales de los recibos se conservan;
la validación usa las identidades de los archivos locales restaurados.

Para repetir las seis pruebas de entrega con las fuentes y el EPR preparado:

```sh
python3 native_cd_r03/original_boot/action_edges/test_cd_delivery.py \
  --evidence local_runs/action_v5/rebuilt \
  --boot native_cd_r03/original_boot \
  --epr intake_r02/recovered/epr20819.24 \
  --output-dir local_runs/comprobacion_v5_nueva
```

El destino de informes debe ser nuevo y ajeno a las capturas. No recompilar
el disco antes de validar o reanudar estos estados: el ISO contiene fechas
y un build posterior puede producir otro BIN. El ISO exacto puede recuperarse
del BIN MODE1/2352 concatenando los 2.048 bytes de usuario de cada sector,
desde el offset 16; debe recuperar SHA-256
`515013340abab7aa31635c67773a4107490a22bbe3929bc2a4cd9337232f1435`.
